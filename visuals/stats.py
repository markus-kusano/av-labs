"""Dark Souls-inspired character stats, soft-cap curves, and weapon scaling for av-labs.

Starting core stats (with room for INT/FAI when spells are added):
  - VIT (Vitality):     Scales max HP and top-left HP bar length.
  - END (Endurance):    Scales max Stamina, stamina regen, guard stability, and Stamina bar length.
  - STR (Strength):     Scales melee damage (with 1.5x two-handed bonus) and poise damage.
  - DEX (Dexterity):    Scales DEX-grade weapons (e.g. Black Knight Greatsword E-scaling, faster weapons later).
  - ADP (Adaptability): Scales Dark Souls 2-style dodge i-frames and Just-Guard Parry window.
"""

from dataclasses import dataclass
from typing import Dict, Sequence

SL1_BASE = {"vit": 10, "end": 10, "str_": 10, "dex": 1, "adp": 1}

SCALING_GRADES: Dict[str, float] = {
    "S": 1.20,
    "A": 0.95,
    "B": 0.72,
    "C": 0.52,
    "D": 0.32,
    "E": 0.14,
    "-": 0.00,
}


def _softcap_gain(val: float, base: float, soft1: float, soft2: float, r1: float, r2: float, r3: float) -> float:
    """Piecewise Dark Souls soft-cap curve above `base` (diminishing returns at soft1 & soft2)."""
    if val <= base:
        return 0.0
    g1 = max(0.0, min(val, soft1) - base) * r1
    g2 = max(0.0, min(val, soft2) - max(base, soft1)) * r2
    g3 = max(0.0, val - max(base, soft2)) * r3
    return g1 + g2 + g3


@dataclass
class PlayerStats:
    """Dark Souls character build (default: balanced SL 15 with DEX=1, ADP=1, Weapon +3)."""
    vit: int = 15
    end: int = 14
    str_: int = 15
    dex: int = 1
    adp: int = 1
    weapon_level: int = 3  # Dark Souls +N upgrade level (e.g. +0..+5 for Black Knight weapons)

    @property
    def soul_level(self) -> int:
        return (
            1
            + (self.vit - SL1_BASE["vit"])
            + (self.end - SL1_BASE["end"])
            + (self.str_ - SL1_BASE["str_"])
            + (self.dex - SL1_BASE["dex"])
            + (self.adp - SL1_BASE["adp"])
        )

    @property
    def max_hp(self) -> float:
        # SL1 (VIT 10) = 100 HP; VIT 15 = 125 HP; VIT 20 = 150 HP; VIT 40 = 220 HP
        return 100.0 + _softcap_gain(self.vit, 10.0, 20.0, 40.0, 5.0, 3.5, 1.5)

    @property
    def max_stamina(self) -> float:
        # SL1 (END 10) = 100; END 14 = 114; END 20 = 135; END 40 = 175
        return 100.0 + _softcap_gain(self.end, 10.0, 20.0, 40.0, 3.5, 2.0, 0.5)

    @property
    def stamina_regen(self) -> float:
        # SL1 (END 10) = 38.0/s; END 14 = 42.8/s; END 25 = 56.0/s
        return 38.0 + _softcap_gain(self.end, 10.0, 25.0, 40.0, 1.2, 0.5, 0.2)

    @property
    def guard_stam_mult(self) -> float:
        # Higher END improves 2H guard stability (less stamina drained per blocked hit)
        red = _softcap_gain(self.end, 10.0, 25.0, 40.0, 0.025, 0.012, 0.004)
        return max(0.55, 1.0 - red)

    @property
    def dodge_iframe_bonus(self) -> float:
        # DS2 Adaptability: widens normalized dodge/roll i-frame window above ADP 1
        return min(0.14, _softcap_gain(self.adp, 1.0, 15.0, 30.0, 0.0055, 0.0030, 0.0010))

    @property
    def parry_window(self) -> float:
        # Base 0.16s Just-Guard Parry window; slight ADP bonus up to 0.21s
        return min(0.21, 0.16 + _softcap_gain(self.adp, 1.0, 15.0, 30.0, 0.0020, 0.0012, 0.0005))

    @property
    def weapon_upgrade_mult(self) -> float:
        # Authentic Dark Souls Twinkling/Special upgrade curve: +10% base AR per +1 level (+3 -> 1.30x, +5 -> 1.50x)
        return 1.0 + 0.10 * max(0, int(self.weapon_level))

    def attack_mult(self, weapon: dict, two_handed: bool = True) -> float:
        """Total AR multiplier combining +N weapon upgrade level and 2H STR/DEX scaling."""
        str_g = SCALING_GRADES.get(weapon.get("str_grade", "B"), 0.50)
        dex_g = SCALING_GRADES.get(weapon.get("dex_grade", "E"), 0.14)
        # Higher weapon upgrade levels also gently sharpen scaling (+4% per level)
        sc_boost = 1.0 + 0.04 * max(0, int(self.weapon_level))
        eff_str = self.str_ * (1.5 if two_handed else 1.0)
        base_str = SL1_BASE["str_"] * (1.5 if two_handed else 1.0)
        str_bonus = _softcap_gain(eff_str, base_str, 40.0, 60.0, 0.048, 0.018, 0.006) * str_g * sc_boost
        dex_bonus = _softcap_gain(self.dex, SL1_BASE["dex"], 25.0, 40.0, 0.035, 0.015, 0.005) * dex_g * sc_boost
        return self.weapon_upgrade_mult * (1.0 + str_bonus + dex_bonus)

    def poise_dmg_mult(self, two_handed: bool = True) -> float:
        eff_str = self.str_ * (1.5 if two_handed else 1.0)
        base_str = SL1_BASE["str_"] * (1.5 if two_handed else 1.0)
        upg = 1.0 + 0.03 * max(0, int(self.weapon_level))
        return upg * (1.0 + _softcap_gain(eff_str, base_str, 40.0, 60.0, 0.018, 0.008, 0.003))

    def summary(self, weapon: dict = None, two_handed: bool = True) -> str:
        ar_txt = f" | Weapon +{self.weapon_level} (AR x{self.attack_mult(weapon, two_handed):.2f})" if weapon else f" | Weapon +{self.weapon_level}"
        return (
            f"SL {self.soul_level} "
            f"(VIT {self.vit}->{self.max_hp:.0f} HP, "
            f"END {self.end}->{self.max_stamina:.0f} STAM, "
            f"STR {self.str_}, DEX {self.dex}, ADP {self.adp}{ar_txt})"
        )


def stats_from_argv(argv: Sequence[str]) -> PlayerStats:
    """Builds PlayerStats from CLI flags (--sl1, --vit, --end, --str, --dex, --adp, --wl / --weapon-level)."""
    if "--sl1" in argv:
        st = PlayerStats(vit=10, end=10, str_=10, dex=1, adp=1, weapon_level=0)
    else:
        st = PlayerStats()  # Balanced SL 15 + Weapon +3 default
    flag_map = {
        "--vit": "vit", "--end": "end", "--str": "str_",
        "--dex": "dex", "--adp": "adp",
        "--wl": "weapon_level", "--weapon-level": "weapon_level",
    }
    for idx, arg in enumerate(argv[1:], 1):
        for flag, attr in flag_map.items():
            min_v = 0 if attr == "weapon_level" else 1
            if arg.startswith(flag + "="):
                setattr(st, attr, max(min_v, int(arg.split("=", 1)[1])))
            elif arg == flag and idx + 1 < len(argv):
                setattr(st, attr, max(min_v, int(argv[idx + 1])))
    return st
