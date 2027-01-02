"""Diagnostic behavior with a local, in-memory distribution provider."""

from importlib.metadata import Distribution, DistributionFinder
import sys

from agentic_systems import _doctor


class CanonicalMetadata(dict):
    """Preserve canonical field spelling in a provider's ordinary mapping."""

    def get_all(self, name, failobj=None):
        return [self[name]] if name in self else failobj

    @property
    def json(self):
        return {
            "name": self["Name"],
            "version": self["Version"],
            "provides_extra": [self["Provides-Extra"]],
            "requires_dist": [self["Requires-Dist"]],
        }


class LocalDistribution(Distribution):
    @property
    def metadata(self):
        return CanonicalMetadata({
            "Name": "agentic-systems",
            "Version": _doctor.__version__,
            "Provides-Extra": "diagnostics",
            "Requires-Dist": 'packaging>=23.2; extra == "diagnostics"',
        })

    def read_text(self, filename):
        return None

    def locate_file(self, path):
        raise FileNotFoundError(path)


class LocalFinder(DistributionFinder):
    def find_spec(self, fullname, path=None, target=None):
        return None

    def find_distributions(self, context=DistributionFinder.Context()):
        if context.name == "agentic-systems":
            yield LocalDistribution()


def test_doctor_preserves_extras_from_a_canonical_metadata_provider(tmp_path, monkeypatch):
    # Override the metadata discovery extension point, leaving the requirement
    # parser, environment markers, module checks and report generation intact.
    monkeypatch.setattr(_doctor, "sdk_file", str(tmp_path / "site" / "pkg" / "__init__.py"))
    monkeypatch.setattr(sys, "meta_path", [LocalFinder(), *sys.meta_path])
    report = _doctor.report()
    assert report["requirements_source"] == "Requires-Dist"
    assert report["distribution_version"] == _doctor.__version__
    assert set(report["dependencies"]) == {"packaging"}
    parser = report["dependencies"]["packaging"]
    assert parser["required"] is False
    assert parser["extras"] == ["diagnostics"]
    assert parser["requirements_by_extra"] == {"diagnostics": ">=23.2"}
