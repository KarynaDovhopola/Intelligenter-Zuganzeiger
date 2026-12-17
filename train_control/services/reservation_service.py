import logging
from django.db import DatabaseError, transaction
from web.models import Fahrstrasse, Gleis, StellwerkAnfrage

logger = logging.getLogger(__name__)

class GleisReservationService:
    @staticmethod
    def get_stellwerk_zustand() -> dict:
        anfragen = StellwerkAnfrage.objects.filter(ergebnis="GENEHMIGT").select_related("zug")
        anfragen_list = [{"zug_nummer": a.zug.zug_nummer} for a in anfragen]

        gleise_liste = []
        for g in Gleis.objects.all():
            aktive_fahrstrasse = (
                Fahrstrasse.objects.filter(gleis=g, ist_aktiv=True)
                .select_related("zug")
                .first()
            )
            gleise_liste.append({
                "gleis_nummer": g.gleis_nummer,
                "sensor_belegt": g.sensor_belegt,
                "zug": aktive_fahrstrasse.zug.zug_nummer if aktive_fahrstrasse else None,
            })

        return {
            "anfragen": anfragen_list,
            "gleise": gleise_liste,
        }

    @staticmethod
    def versuche_gleis_reservierung(zug) -> tuple[bool, str]:
        try:
            with transaction.atomic():
                bereits_reserviert = (
                    StellwerkAnfrage.objects.filter(
                        zug=zug,
                        ergebnis="GENEHMIGT",
                        zugewiesenes_gleis__isnull=False,
                    )
                    .select_related("zugewiesenes_gleis")
                    .first()
                )

                if bereits_reserviert:
                    gleis_nummer = bereits_reserviert.zugewiesenes_gleis.gleis_nummer
                    return (
                        False,
                        f"Du hast bereits eine Freigabe! Einfahrt erlaubt auf Gleis {gleis_nummer}.",
                    )

                anfrage = StellwerkAnfrage.objects.create(zug=zug, ergebnis="OFFEN")

                freies_gleis = (
                    Gleis.objects.filter(sensor_belegt=False)
                    .exclude(reservierungen__ist_aktiv=True)
                    .select_for_update()
                    .first()
                )

                if freies_gleis:
                    Fahrstrasse.objects.create(zug=zug, gleis=freies_gleis, ist_aktiv=True)

                    anfrage.ergebnis = "GENEHMIGT"
                    anfrage.zugewiesenes_gleis = freies_gleis
                    anfrage.save()

                    zug.status = "FAHRT"
                    zug.save()

                    return True, f"Einfahrt erlaubt auf Gleis {freies_gleis.gleis_nummer}!"

                anfrage.ergebnis = "ABGEWIESEN"
                anfrage.save()

                return False, "Kein Gleis frei. Bitte warten am Einfahrtssignal!"
        except DatabaseError as e:
            logger.exception("Datenbankfehler bei der Reservierung: %s", e)
            return False, "Systemfehler bei der Gleissuche."

    @staticmethod
    def belege_gleis_fuer_zug(zug) -> tuple[bool, str, object | None]:
        try:
            with transaction.atomic():
                fahrstrasse = (
                    Fahrstrasse.objects.filter(zug=zug, ist_aktiv=True)
                    .select_related("gleis")
                    .first()
                )
                anfrage = (
                    StellwerkAnfrage.objects.filter(
                        zug=zug,
                        ergebnis="GENEHMIGT",
                        zugewiesenes_gleis__isnull=False,
                    )
                    .first()
                )
                if not fahrstrasse:
                    return False, "Du hast noch keine Fahrstraßen-Freigabe!", None

                gleis = fahrstrasse.gleis
                gleis.sensor_belegt = True
                gleis.save()

                if anfrage:
                    anfrage.ergebnis = "BEENDEN"
                    anfrage.save()

                zug.status = "GEPARKT"
                zug.save()

                return True, f"Gleis {gleis.gleis_nummer} erfolgreich besetzt!", gleis.gleis_nummer
        except DatabaseError as e:
            logger.exception("Fehler beim Einfahren: %s", e)
            return False, "Systemfehler beim Einfahrvorgang.", None