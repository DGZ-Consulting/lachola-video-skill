import wave, array, math, sys
w = wave.open(sys.argv[1]); sr = w.getframerate(); n = w.getnframes()
a = array.array('h', w.readframes(n)); hop = sr // 100
env = [10*math.log10(sum(v*v for v in a[i:i+hop])/hop/32768**2 + 1e-12) for i in range(0, len(a)-hop, hop)]
for rng in sys.argv[2:]:
    s, e = map(float, rng.split('-'))
    print(f"--- {s}-{e}")
    row = []
    for k in range(int(s*100), int(e*100), 2):
        row.append(f"{k/100:.2f}:{env[k]:.0f}")
    for i in range(0, len(row), 10): print('  '.join(row[i:i+10]))
