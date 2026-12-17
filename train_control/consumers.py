import json
import logging
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from train_control.services.reservation_service import GleisReservationService
from train_control.services.session_service import StellwerkSessionService

logger = logging.getLogger(__name__)


class StellwerkConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        user = self.scope["user"]

        if not user.is_authenticated:
            await self.reject()
            return

        # 1. Fall: Der User ist ein Dispatcher
        ist_dispatcher = await database_sync_to_async(StellwerkSessionService.check_group)(
            user, "Dispatcher"
        )
        if ist_dispatcher:
            self.room_group_name = "stellwerk_dispatcher"
            await self.channel_layer.group_add(self.room_group_name, self.channel_name)
            await self.accept()
            logger.info("🟢 Dispatcher %s verbunden.", user)
            return

        # 2. Fall: Der User ist ein Lokführer, dann holt den aktiven Zug
        zug = await database_sync_to_async(StellwerkSessionService.get_aktiven_zug_fuer_user)(user)

        if zug:
            self.room_group_name = f"zug_{zug.zug_nummer.replace(' ', '_')}"
            await self.channel_layer.group_add(self.room_group_name, self.channel_name)
            await self.accept()
            logger.info("🚂 Lokführer %s für %s verbunden.", user, zug.zug_nummer)
        else:
            self.room_group_name = None
            await self.accept()
            logger.info("🟡 Lokführer %s ohne aktiven Zug verbunden.", user)

    async def disconnect(self, close_code):
        if getattr(self, "room_group_name", None):
            await self.channel_layer.group_discard(self.room_group_name, self.channel_name)
        logger.info("🔴 Verbindung getrennt.")

    async def receive(self, text_data):
        data = json.loads(text_data)
        nachrichten_typ = data.get("type")
        user = self.scope["user"]

        if not user.is_authenticated:
            await self.send(text_data=json.dumps({"status": "error", "message": "Nicht eingeloggt!"}))
            return

        # Lokführer brauchen zwingend einen aktiven Zug.
        zug = None
        ist_dispatcher = await database_sync_to_async(StellwerkSessionService.check_group)(
            user, "Dispatcher"
        )
        if not ist_dispatcher:
            zug = await database_sync_to_async(StellwerkSessionService.get_aktiven_zug_fuer_user)(user)
            if not zug:
                await self.send(
                    text_data=json.dumps({"status": "error", "message": "Keine aktive Fahrt gefunden."})
                )
                return

        # --- FALL 1: EINFAHRT ANFRAGEN (Lokführer) ---
        if nachrichten_typ == "einfahrt_anfrage" and zug:
            _, info_nachricht = await database_sync_to_async(
                GleisReservationService.versuche_gleis_reservierung
            )(zug)

            # 1. Antwort direkt an den Lokführer schicken
            await self.send(text_data=json.dumps({"status": "update", "message": info_nachricht}))

            # 2. Update an ALLE Dispatcher in der Gruppe senden
            aktueller_zustand = await database_sync_to_async(
                GleisReservationService.get_stellwerk_zustand
            )()
            await self.channel_layer.group_send(
                "stellwerk_dispatcher",
                {
                    "type": "stellwerk.update.event",  # Channels konvertiert Punkte zu Unterstrichen
                    "data": aktueller_zustand,
                    "log_message": f"📢 {zug.zug_nummer}: {info_nachricht}",
                },
            )

        # --- FALL 2: ZUG FÄHRT LOS (Lokführer) ---
        elif nachrichten_typ == "zug_faehrt_los" and zug:
            erfolg, info_nachricht, gleis = await database_sync_to_async(
                GleisReservationService.belege_gleis_fuer_zug
            )(zug)
            if erfolg:
                # 1. Antwort direkt an den Lokführer schicken
                await self.send(
                    text_data=json.dumps(
                        {"status": "update", "message": info_nachricht, "gleis": gleis}
                    )
                )

                # 2. Update an ALLE Dispatcher in der Gruppe senden
                aktueller_zustand = await database_sync_to_async(
                    GleisReservationService.get_stellwerk_zustand
                )()
                await self.channel_layer.group_send(
                    "stellwerk_dispatcher",
                    {
                        "type": "stellwerk.update.event",
                        "data": aktueller_zustand,
                        "log_message": f"🚨 {zug.zug_nummer}: {info_nachricht}",
                    },
                )
            else:
                await self.send(text_data=json.dumps({"status": "error", "message": info_nachricht}))

    # Diese Methode MUSS exakt so heißen, damit sie das Gruppen-Event empfängt
    async def stellwerk_update_event(self, event):
        """Wird aufgerufen, wenn ein Event an 'stellwerk_dispatcher' gesendet wird"""
        await self.send(
            text_data=json.dumps({
                "type": "system_update",
                "data": event["data"],
                "message": event["log_message"],
            })
        )

    async def zug_befehl(self, event):
        await self.send(
            text_data=json.dumps({
                "status": "befehl",
                "message": event["message"],
            })
        )