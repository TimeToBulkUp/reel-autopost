# .env の IG_ACCESS_TOKEN と IG_USERNAME を、画面から入力して保存する。
# 値は画面以外のどこにも出さない（ログ・コンソールに表示しない）。
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$envPath = Join-Path $root '.env'
$examplePath = Join-Path $root '.env.example'

function Show-Info($text, $title) {
    [System.Windows.Forms.MessageBox]::Show($text, $title,
        [System.Windows.Forms.MessageBoxButtons]::OK,
        [System.Windows.Forms.MessageBoxIcon]::Information) | Out-Null
}
function Show-Warn($text, $title) {
    [System.Windows.Forms.MessageBox]::Show($text, $title,
        [System.Windows.Forms.MessageBoxButtons]::OK,
        [System.Windows.Forms.MessageBoxIcon]::Warning) | Out-Null
}

# .env がなければ .env.example から作る
if (-not (Test-Path $envPath)) {
    if (Test-Path $examplePath) {
        Copy-Item $examplePath $envPath
    } else {
        Show-Warn ".env も .env.example も見つかりません。`n場所: $root" "設定ファイルがありません"
        return
    }
}

function Read-EnvLines {
    $raw = [System.IO.File]::ReadAllText($envPath, [System.Text.Encoding]::UTF8)
    return ($raw -split "`r?`n")
}

function Get-EnvValue($lines, $key) {
    foreach ($line in $lines) {
        if ($line.TrimStart().StartsWith('#')) { continue }
        if ($line -notmatch '=') { continue }
        $parts = $line -split '=', 2
        if ($parts[0].Trim() -eq $key) { return $parts[1].Trim().Trim('"').Trim("'") }
    }
    return ''
}

# 1行だけ差し替える（他の行とコメントはそのまま残す）
function Set-EnvValue($lines, $key, $value) {
    $out = New-Object System.Collections.Generic.List[string]
    $done = $false
    foreach ($line in $lines) {
        if ((-not $line.TrimStart().StartsWith('#')) -and ($line -match '=') -and
            (($line -split '=', 2)[0].Trim() -eq $key)) {
            $out.Add("$key=$value")
            $done = $true
        } else {
            $out.Add($line)
        }
    }
    if (-not $done) { $out.Add("$key=$value") }
    return $out.ToArray()
}

$lines = Read-EnvLines
$curUser = Get-EnvValue $lines 'IG_USERNAME'
$hasToken = (Get-EnvValue $lines 'IG_ACCESS_TOKEN') -ne ''

# ---- 画面 ----
$form = New-Object System.Windows.Forms.Form
$form.Text = 'Instagram 投稿の設定'
$form.Size = New-Object System.Drawing.Size(620, 400)
$form.StartPosition = 'CenterScreen'
$form.FormBorderStyle = 'FixedDialog'
$form.MaximizeBox = $false
$form.MinimizeBox = $false
$form.Font = New-Object System.Drawing.Font('Yu Gothic UI', 10)

$lbl1 = New-Object System.Windows.Forms.Label
$lbl1.Text = 'アクセストークン'
$lbl1.Location = New-Object System.Drawing.Point(20, 20)
$lbl1.Size = New-Object System.Drawing.Size(560, 22)
$form.Controls.Add($lbl1)

$hint1 = New-Object System.Windows.Forms.Label
if ($hasToken) {
    $hint1.Text = '※ すでに保存済みです。変えるときだけ、新しいトークンを貼り付けてください（空のままなら今の値を残します）'
} else {
    $hint1.Text = '※ Metaの画面でコピーしたトークンを、ここに貼り付けます（Ctrl+V）'
}
$hint1.ForeColor = [System.Drawing.Color]::DimGray
$hint1.Location = New-Object System.Drawing.Point(20, 44)
$hint1.Size = New-Object System.Drawing.Size(565, 40)
$form.Controls.Add($hint1)

$txtToken = New-Object System.Windows.Forms.TextBox
$txtToken.Multiline = $true
$txtToken.ScrollBars = 'Vertical'
$txtToken.Location = New-Object System.Drawing.Point(20, 86)
$txtToken.Size = New-Object System.Drawing.Size(560, 90)
$form.Controls.Add($txtToken)

$lbl2 = New-Object System.Windows.Forms.Label
$lbl2.Text = '投稿先のユーザー名（@は不要）'
$lbl2.Location = New-Object System.Drawing.Point(20, 190)
$lbl2.Size = New-Object System.Drawing.Size(560, 22)
$form.Controls.Add($lbl2)

$txtUser = New-Object System.Windows.Forms.TextBox
$txtUser.Text = $curUser
$txtUser.Location = New-Object System.Drawing.Point(20, 214)
$txtUser.Size = New-Object System.Drawing.Size(300, 28)
$form.Controls.Add($txtUser)

$hint2 = New-Object System.Windows.Forms.Label
$hint2.Text = '※ 別のアカウントへの誤投稿を防ぐために使います。必須です'
$hint2.ForeColor = [System.Drawing.Color]::DimGray
$hint2.Location = New-Object System.Drawing.Point(20, 246)
$hint2.Size = New-Object System.Drawing.Size(560, 22)
$form.Controls.Add($hint2)

$lblPath = New-Object System.Windows.Forms.Label
$lblPath.Text = "保存先: $envPath"
$lblPath.ForeColor = [System.Drawing.Color]::DimGray
$lblPath.Location = New-Object System.Drawing.Point(20, 274)
$lblPath.Size = New-Object System.Drawing.Size(565, 40)
$form.Controls.Add($lblPath)

$btnSave = New-Object System.Windows.Forms.Button
$btnSave.Text = '保存する'
$btnSave.Location = New-Object System.Drawing.Point(350, 315)
$btnSave.Size = New-Object System.Drawing.Size(110, 34)
$form.Controls.Add($btnSave)

$btnClose = New-Object System.Windows.Forms.Button
$btnClose.Text = '閉じる'
$btnClose.Location = New-Object System.Drawing.Point(470, 315)
$btnClose.Size = New-Object System.Drawing.Size(110, 34)
$form.Controls.Add($btnClose)
$form.CancelButton = $btnClose

$btnSave.Add_Click({
    # 貼り付けで混ざる空白・改行は取り除く
    $tok = ($txtToken.Text -replace '\s', '')
    $usr = $txtUser.Text.Trim().TrimStart('@')

    if ($usr -eq '') {
        Show-Warn 'ユーザー名を入れてください。' '未入力'
        return
    }
    if (($tok -eq '') -and (-not $hasToken)) {
        Show-Warn 'アクセストークンを貼り付けてください。' '未入力'
        return
    }

    try {
        $lines = Read-EnvLines
        if ($tok -ne '') { $lines = Set-EnvValue $lines 'IG_ACCESS_TOKEN' $tok }
        $lines = Set-EnvValue $lines 'IG_USERNAME' $usr

        $text = ($lines -join "`n").TrimEnd("`n") + "`n"
        $tmp = "$envPath.tmp"
        $utf8 = New-Object System.Text.UTF8Encoding($false)
        [System.IO.File]::WriteAllText($tmp, $text, $utf8)
        [System.IO.File]::Copy($tmp, $envPath, $true)
        Remove-Item $tmp -Force
    } catch {
        Show-Warn ("保存できませんでした。`n" + $_.Exception.Message) 'エラー'
        return
    }

    $txtToken.Clear()
    Show-Info "保存しました。`n`nこのあと Claude に「入れた」と伝えてください。`n接続を確認します。" '完了'
    $form.Close()
})

$btnClose.Add_Click({ $form.Close() })

$txtToken.Select()
$form.Topmost = $true
$form.Add_Shown({ $form.Activate() })
[void]$form.ShowDialog()
$form.Dispose()
