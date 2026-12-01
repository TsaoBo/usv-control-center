from app.config import Settings
from app.ros.protocol import Bridge


def create_bridge(settings: Settings) -> Bridge:
    if settings.bridge_mode == "fake":
        from app.ros.fake_bridge import FakeBridge

        return FakeBridge()
    from app.ros.bridge_node import RosBridge

    return RosBridge()
