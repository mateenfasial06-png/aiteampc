from app.resource_manager import build_resource_status


def test_resource_manager_uses_conservative_fallback_without_memory(monkeypatch):
    import app.resource_manager as resource_manager

    monkeypatch.setattr(resource_manager, "psutil", None)
    result = build_resource_status({"memory": None, "cpu": {"logical_cores": 4}})
    assert result["recommended_concurrency"]["heavy_local_inference"] == 0
    assert result["recommended_concurrency"]["medium_build_or_test"] == 0
    assert result["recommended_concurrency"]["light_background_jobs"] == 1


def test_resource_manager_restricts_work_when_cpu_is_busy(monkeypatch):
    class Memory:
        total = 16 * 1024**3
        available = 12 * 1024**3
        percent = 25

    class FakePsutil:
        @staticmethod
        def virtual_memory():
            return Memory()

        @staticmethod
        def cpu_percent(interval=0.1):
            return 92

    monkeypatch.setattr("app.resource_manager.psutil", FakePsutil)
    result = build_resource_status({"cpu": {"logical_cores": 8}})
    limits = result["recommended_concurrency"]
    assert limits["heavy_local_inference"] == 0
    assert limits["medium_build_or_test"] == 0
