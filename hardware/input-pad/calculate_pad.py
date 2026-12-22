"""Linear midband model; not a codec measurement or transient/single-ended model."""
from math import log10, sqrt

R = (8250, 1690, 1130)
BLEED = 470_000
ADC_FS = 1.42
REFERENCE = sqrt(0.6)
PEAK = REFERENCE * 10**(24/20)

def par(a, b):
    return a*b/(a+b)

def model(tap, load, rs):
    lower = par(sum(R[tap:]), par(load, BLEED))
    zin = sum(R[:tap]) + lower
    gain = lower/(rs+zin)
    return gain, zin

def db(g):
    return 20*log10(g)

if __name__ == "__main__":
    print("Assumed symmetric per-leg load, 50 ohm source/leg, 470k bleed/leg")
    for load in (40_000, 80_000):
        for tap, mode in enumerate((0, -12, -20)):
            g, z = model(tap, load, 50)
            g1, _ = model(tap, load, 0)
            g2, _ = model(tap, load, 100)
            cmrr = db((g1+g2)/2/abs(g1-g2))
            print(f"{load:5} ohm {mode:3} dB: gain={db(g):.3f} dB, differential Zin={2*z/1000:.3f} kohm, "
                  f"+24 dBu -> {PEAK*g:.4f} Vrms, clipping={db(ADC_FS/(REFERENCE*g)):.3f} dBu, "
                  f"ideal-resistor source-imbalance CMRR={cmrr:.2f} dB")
    print(f"Ideal unloaded ladder resistor Rtop power, +24 dBu single leg: {PEAK**2*R[0]/sum(R)**2*1000:.2f} mW")
