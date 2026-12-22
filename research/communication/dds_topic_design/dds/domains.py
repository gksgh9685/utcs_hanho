"""Domain selection for simulator communication."""
import os
from pathlib import Path
from xml.etree import ElementTree
from dataclasses import dataclass


@dataclass(frozen=True)
class Domains:
    external: int = 71
    internal: int = 75

    def __post_init__(self):
        if any(type(n) is not int or n < 0 for n in (self.external, self.internal)):
            raise ValueError("Domain IDs must be non-negative integers")
        if self.external == self.internal:
            raise ValueError("External and internal domains must be different")

    @classmethod
    def load(cls, env=None):
        env = os.environ if env is None else env
        values = {}
        for name in ("external", "internal"):
            key = f"UTCS_{name.upper()}_DOMAIN"
            if key in env:
                if not env[key].isdecimal():
                    raise ValueError(f"{key} must be a non-negative integer")
                values[name] = int(env[key])
        return cls(**values)

    @classmethod
    def for_process(cls):
        """Load the bundled LAN settings unless the caller provided Cyclone DDS XML."""
        domains = cls.load()
        if not os.environ.get("CYCLONEDDS_URI"):
            config = Path(__file__).resolve().parents[1] / "config" / "multicast.xml"
            root = ElementTree.parse(config).getroot()
            for block, number in zip(root.findall("Domain"),
                                     (domains.external, domains.internal), strict=True):
                block.set("Id", str(number))
            os.environ["CYCLONEDDS_URI"] = ElementTree.tostring(root, encoding="unicode")
        return domains
