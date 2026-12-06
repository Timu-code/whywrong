"""제출 언어 (웹 확장 기능): 컴파일러·런타임이 있는 언어만 검사한다."""
import pytest

from src.runner import OK, CompileError, available_langs, run

AVAIL = available_langs()

# P01(연속 K일 합의 최댓값)의 같은 버그: 최댓값을 0으로 시작해서 합이 모두 음수면 틀린다.
WRONG = {
    "c": r"""#include <stdio.h>
int a[100005];
int main(){int n,k;scanf("%d %d",&n,&k);for(int i=0;i<n;i++)scanf("%d",&a[i]);
long long s=0,best=0;for(int i=0;i<k;i++)s+=a[i];if(s>best)best=s;
for(int i=k;i<n;i++){s+=a[i]-a[i-k];if(s>best)best=s;}printf("%lld\n",best);return 0;}
""",
    "cpp": r"""#include <iostream>
#include <vector>
#include <algorithm>
using namespace std;
int main(){int n,k;cin>>n>>k;vector<long long>a(n);for(auto&x:a)cin>>x;
long long s=0,best=0;for(int i=0;i<k;i++)s+=a[i];best=max(best,s);
for(int i=k;i<n;i++){s+=a[i]-a[i-k];best=max(best,s);}cout<<best<<"\n";}
""",
    "java": r"""import java.util.*;import java.io.*;
public class Main{public static void main(String[] x)throws IOException{
BufferedReader br=new BufferedReader(new InputStreamReader(System.in));
StringTokenizer st=new StringTokenizer(br.readLine());int n=Integer.parseInt(st.nextToken()),k=Integer.parseInt(st.nextToken());
st=new StringTokenizer(br.readLine());long[] a=new long[n];for(int i=0;i<n;i++)a[i]=Long.parseLong(st.nextToken());
long s=0,best=0;for(int i=0;i<k;i++)s+=a[i];best=Math.max(best,s);
for(int i=k;i<n;i++){s+=a[i]-a[i-k];best=Math.max(best,s);}System.out.println(best);}}
""",
    "js": r"""const [l1, l2] = require("fs").readFileSync(0, "utf8").split("\n");
const [n, k] = l1.split(" ").map(Number); const a = l2.trim().split(/\s+/).map(Number);
let s = 0, best = 0; for (let i = 0; i < k; i++) s += a[i]; best = Math.max(best, s);
for (let i = k; i < n; i++) { s += a[i] - a[i - k]; best = Math.max(best, s); } console.log(best);
""",
    "ts": r"""const [l1, l2]: string[] = require("fs").readFileSync(0, "utf8").split("\n");
const [n, k]: number[] = l1.split(" ").map(Number); const a: number[] = l2.trim().split(/\s+/).map(Number);
let s: number = 0, best: number = 0; for (let i = 0; i < k; i++) s += a[i]; best = Math.max(best, s);
for (let i = k; i < n; i++) { s += a[i] - a[i - k]; best = Math.max(best, s); } console.log(best);
""",
}
EXT = {"c": ".c", "cpp": ".cpp", "java": ".java", "js": ".js", "ts": ".ts"}


@pytest.mark.parametrize("lang", list(WRONG))
def test_run_each_language(lang, tmp_path):
    if lang not in AVAIL:
        pytest.skip(f"이 PC에 {lang} 컴파일러·런타임 없음")
    src = tmp_path / ("bug" + EXT[lang])
    src.write_text(WRONG[lang], encoding="utf-8")
    r = run(str(src), "3 2\n1 2 3\n", time_limit=5.0)
    assert r.status == OK and r.stdout.strip() == "5", r
    assert run(str(src), "2 2\n-1 -2\n", time_limit=5.0).stdout.strip() == "0"   # 버그: 정답은 -3


@pytest.mark.parametrize("lang", list(WRONG))
def test_explain_finds_counterexample(lang, monkeypatch):
    if lang not in AVAIL:
        pytest.skip(f"이 PC에 {lang} 컴파일러·런타임 없음")
    import src.diagnose as dg
    from src.pipeline import explain
    monkeypatch.setattr(dg, "diagnose", lambda *a, **k: {"type": None, "rule_type": None, "line": None,
                                                         "explanation": "", "fix_hint": "", "llm_time": 0.0})
    rec = explain("P01", WRONG[lang], method="edge", lang=lang)
    assert rec["found"] and rec["fail_status"] == "WA" and rec["lang"] == lang


def test_compile_error_is_reported(tmp_path):
    if "cpp" not in AVAIL:
        pytest.skip("g++ 없음")
    src = tmp_path / "bad.cpp"
    src.write_text("int main( { return 0; }\n", encoding="utf-8")
    with pytest.raises(CompileError, match="컴파일 오류"):
        run(str(src), "", 2.0)


def test_python_always_available():
    assert AVAIL[0] == "python"
