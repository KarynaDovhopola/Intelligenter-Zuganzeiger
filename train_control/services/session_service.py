from web.models import Fahrt

class StellwerkSessionService:
    DISPATCHER_GROUP = "Dispatcher"

    @classmethod
    def check_group(cls, user, group_name: str = DISPATCHER_GROUP) -> bool:
        return user.groups.filter(name=group_name).exists()

    @staticmethod
    def get_aktiven_zug_fuer_user(user):
        fahrt = (
            Fahrt.objects.filter(lokfuehrer=user, fahrt_ende__isnull=True)
            .select_related("zug")
            .first()
        )
        return fahrt.zug if fahrt else None