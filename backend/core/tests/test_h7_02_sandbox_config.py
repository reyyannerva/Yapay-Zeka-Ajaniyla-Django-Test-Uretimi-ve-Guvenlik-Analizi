"""H7-02 / #53: Docker sandbox argv'si ve sınırları (Docker çalıştırmaz; argv sözleşmesini doğrular)."""
import os

import pytest

from core.sandbox import config

ARGS = dict(docker="docker", image="testkalkan-sandbox:h7-02", name="testkalkan-run-7-abcdef12",
            workspace="/var/tk/tk-run-7-aaaa", limits=config.SandboxLimits())


def argv(**kw):
    data = {**ARGS, "env": config.sandbox_environment(settings_module="tk_sandbox_settings"),
            "command": ["-m", "pytest"], **kw}
    return config.docker_run_argv(**data)


def pairs(a):
    return list(zip(a, a[1:]))


def test_argv_applies_every_isolation_constraint():
    a = argv()
    p = pairs(a)
    for flag, value in [("--network", "none"), ("--user", "10001:10001"), ("--cap-drop", "ALL"),
                        ("--security-opt", "no-new-privileges"), ("--ipc", "private"), ("--pids-limit", "256"),
                        ("--cpus", "1"), ("--memory", "768m"), ("--memory-swap", "768m"),
                        ("--ulimit", "core=0:0"), ("--workdir", "/sandbox/work")]:
        assert (flag, value) in p, flag
    assert "--read-only" in a and "--interactive" in a
    tmpfs = [v for f, v in p if f == "--tmpfs"]
    assert len(tmpfs) == 2 and all("noexec" in t and "nosuid" in t and "nodev" in t and "size=" in t for t in tmpfs)
    mounts = [v for f, v in p if f == "--mount"]
    assert mounts == ["type=bind,source=/var/tk/tk-run-7-aaaa,target=/sandbox/work,readonly"]
    assert a[a.index("--entrypoint") + 1] == "python" and a[a.index("--entrypoint") + 2] == ARGS["image"]


def test_argv_contains_no_dangerous_option():
    joined = " ".join(argv())
    for bad in config.FORBIDDEN_DOCKER_OPTIONS:
        assert bad not in joined
    a = argv()
    assert "docker.sock" not in joined and "-v" not in a and "--volume" not in a
    assert not any(x == "--pid" or x.startswith("--pid=") or x in ("--net", "--uts", "--userns") for x in a)


def test_environment_is_a_fixed_allowlist_and_never_copies_backend_secrets(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "canary-secret-key-xyz")
    monkeypatch.setenv("DATABASE_URL", "postgres://u:canary-db-pass@h/db")
    monkeypatch.setenv("GROQ_API_KEY", "gsk_canary")
    env = config.sandbox_environment(settings_module="tk_sandbox_settings")
    assert set(env) == {"HOME", "PYTHONDONTWRITEBYTECODE", "PYTHONHASHSEED", "PYTHONUNBUFFERED", "TMPDIR",
                        "DJANGO_SETTINGS_MODULE", "PYTHONPATH", "PATH"}
    joined = " ".join(argv(env=env))
    assert "canary" not in joined and "TK_NONCE" not in joined  # nonce ortamla değil stdin ile verilir
    assert os.environ["SECRET_KEY"] not in joined


@pytest.mark.parametrize("module", ["a;rm -rf /", "x y", "", "../evil"])
def test_environment_rejects_unsafe_settings_module(module):
    with pytest.raises(ValueError):
        config.sandbox_environment(settings_module=module)


def test_env_values_with_newline_or_bad_keys_are_rejected():
    with pytest.raises(ValueError):
        argv(env={"A": "x\ny"})
    with pytest.raises(ValueError):
        argv(env={"bad-key": "x"})


@pytest.mark.parametrize("field,value", [("image", "Bad Image"), ("image", "x;rm"), ("name", "other-container"),
                                         ("workspace", "relative/path"), ("workspace", "/a,source=/"),
                                         ("workspace", "/a/../etc")])
def test_argv_rejects_unsafe_image_name_or_workspace(field, value):
    with pytest.raises(ValueError):
        argv(**{field: value})


def test_limits_cannot_exceed_hard_caps_or_fall_below_minimums():
    lim = config.clamp_limits({"cpus": 64, "memory_mb": 10**6, "pids": 10**6, "total_timeout_s": 10**6,
                               "per_test_timeout_s": 10**6, "tmpfs_mb": 10**6, "output_bytes": 10**12})
    caps = config.HARD_CAPS
    assert (lim.cpus, lim.memory_mb, lim.pids, lim.total_timeout_s, lim.per_test_timeout_s, lim.tmpfs_mb,
            lim.output_bytes) == (caps.cpus, caps.memory_mb, caps.pids, caps.total_timeout_s,
                                  caps.per_test_timeout_s, caps.tmpfs_mb, caps.output_bytes)
    low = config.clamp_limits({"pids": 0, "memory_mb": 1})
    assert low.pids == 32 and low.memory_mb == 128


@pytest.mark.parametrize("overrides", [{"privileged": True}, {"network": "host"}, {"cpus": "2"}, {"pids": True}])
def test_unknown_or_non_numeric_limits_are_errors_not_silently_ignored(overrides):
    with pytest.raises(ValueError):
        config.clamp_limits(overrides)


def test_settings_sandbox_is_disabled_by_default_and_image_validated(settings):
    assert config.SandboxSettings.from_settings().enabled is False
    settings.SANDBOX = {**settings.SANDBOX, "IMAGE": "evil image; rm"}
    with pytest.raises(ValueError):
        config.SandboxSettings.from_settings()


def test_container_name_is_run_scoped():
    assert config.container_name(42, "0123abcd") == "testkalkan-run-42-0123abcd"
    with pytest.raises(ValueError):
        config.container_name(42, "ZZ")
