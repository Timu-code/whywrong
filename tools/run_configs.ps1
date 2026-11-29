# 실험 설정 여러 개를 차례로 돌린다 (밤새 돌려 둘 때).
#   powershell -ExecutionPolicy Bypass -File tools\run_configs.ps1 prompt_v3 exp_model_7b
# - 진행은 logs\<설정>.log (UTF-8), 전체 상태는 logs\status.txt
# - 실행 중에는 PC가 절전으로 들어가지 않게 요청한다 (설정은 바꾸지 않음, 끝나면 자동 해제)
# - run_eval은 이어서 돌 수 있으므로, 실패(예: Ollama 끊김)하면 1분 쉬고 최대 3번 다시 실행한다
param([Parameter(Mandatory = $true, ValueFromRemainingArguments = $true)][string[]]$Configs)
$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root ".venv\Scripts\python.exe"
$logs = Join-Path $root "logs"
New-Item -ItemType Directory -Force $logs | Out-Null
$status = Join-Path $logs "status.txt"
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUNBUFFERED = "1"
Set-Location $root

Add-Type -Namespace Win -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);'
[Win.Power]::SetThreadExecutionState([uint32]"0x80000001") | Out-Null   # ES_CONTINUOUS | ES_SYSTEM_REQUIRED

function Say($msg) {
    [System.IO.File]::AppendAllText($status, "$(Get-Date -Format 'MM/dd HH:mm:ss')  $msg`r`n", [System.Text.UTF8Encoding]::new($false))
}

Say "시작: $($Configs -join ', ')"
foreach ($cfg in $Configs) {
    $log = Join-Path $logs "$cfg.log"
    for ($try = 1; $try -le 4; $try++) {
        Say "$cfg 실행 (시도 $try)"
        # cmd로 넘겨 파이썬 출력(UTF-8)을 그대로 파일에 붙인다 (PowerShell 5.1의 >>는 UTF-16으로 씀)
        cmd /c "`"$py`" eval/run_eval.py --config configs/$cfg.yaml >> `"$log`" 2>&1"
        $code = $LASTEXITCODE
        Say "$cfg 끝남 (종료 코드 $code)"
        if ($code -eq 0) { break }
        Start-Sleep -Seconds 60
    }
}
Say "모두 끝남"
[Win.Power]::SetThreadExecutionState([uint32]"0x80000000") | Out-Null
