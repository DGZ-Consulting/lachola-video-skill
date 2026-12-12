import wave, array, math, sys
w = wave.open(sys.argv[1]); sr = w.getframerate(); n = w.getnframes()
a = array.array('h', w.readframes(n))
hop = sr // 100  # 10ms
env = []
for i in range(0, len(a) - hop, hop):
    s = 0
    for v in a[i:i+hop]: s += v*v
    env.append(10*math.log10(s/hop/32768**2 + 1e-12))
def at(t): return env[min(len(env)-1, max(0, int(t*100)))]
def snap(t, win=0.15):
    lo, hi = int((t-win)*100), int((t+win)*100)
    best = min(range(lo, hi+1), key=lambda k: env[k])
    return best/100, env[best]
for t in [float(x) for x in sys.argv[2:]]:
    s, db = snap(t)
    ctx = ' '.join(f"{env[k]:.0f}" for k in range(int(t*100)-15, int(t*100)+16, 3))
    print(f"want {t:6.2f} -> snap {s:6.2f} ({db:.1f} dB)   ctx: {ctx}")
