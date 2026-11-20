"""P00 입력 생성기. 같은 인자면 항상 같은 출력."""
import argparse
import random

N_MAX, V = 100, 1000

ap = argparse.ArgumentParser()
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--mode", choices=["random", "small", "max"], default="random")
ap.add_argument("--max_n", type=int, default=20)
args = ap.parse_args()
rng = random.Random(args.seed)

if args.mode == "random":
    n = rng.randint(1, min(args.max_n, N_MAX))
    a = [rng.randint(-V, V) for _ in range(n)]
elif args.mode == "small":
    # 작은 n, 작은 값 범위: 같은 값·음수만·0 같은 특수한 경우가 자주 나온다
    n = rng.randint(1, min(args.max_n, N_MAX))
    a = [rng.randint(-3, 3) for _ in range(n)]
else:  # max: 최대 크기, 극단값 위주
    n = N_MAX
    a = [rng.choice([-V, V, rng.randint(-V, V)]) for _ in range(n)]

print(n)
print(*a)
