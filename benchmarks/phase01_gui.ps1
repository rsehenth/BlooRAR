param([Parameter(Mandatory)][string] $Exe, [switch] $NativePickers)
$ErrorActionPreference = 'Stop'
$Exe = (Resolve-Path -LiteralPath $Exe).Path
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, System.Drawing, System.Windows.Forms
Add-Type -Namespace BlooRAR.Test -Name Desktop -MemberDefinition '
    [System.Runtime.InteropServices.DllImport("user32.dll")]
    public static extern System.IntPtr GetForegroundWindow();
    [System.Runtime.InteropServices.DllImport("user32.dll")]
    public static extern bool SetCursorPos(int x, int y);
    [System.Runtime.InteropServices.DllImport("user32.dll")]
    public static extern void mouse_event(uint flags, int x, int y, uint data, System.UIntPtr extra);
    private delegate bool EnumerateChild(System.IntPtr hwnd, System.IntPtr state);
    [System.Runtime.InteropServices.DllImport("user32.dll")]
    private static extern bool EnumChildWindows(System.IntPtr hwnd, EnumerateChild callback, System.IntPtr state);
    [System.Runtime.InteropServices.DllImport("user32.dll")]
    private static extern int GetDlgCtrlID(System.IntPtr hwnd);
    [System.Runtime.InteropServices.DllImport("user32.dll", CharSet=System.Runtime.InteropServices.CharSet.Unicode)]
    private static extern int GetClassName(System.IntPtr hwnd, System.Text.StringBuilder name, int length);
    [System.Runtime.InteropServices.DllImport("user32.dll", CharSet=System.Runtime.InteropServices.CharSet.Unicode)]
    private static extern int GetWindowText(System.IntPtr hwnd, System.Text.StringBuilder text, int length);
    [System.Runtime.InteropServices.DllImport("user32.dll", CharSet=System.Runtime.InteropServices.CharSet.Unicode)]
    public static extern System.IntPtr SendMessage(System.IntPtr hwnd, uint message, System.IntPtr parameter, string text);
    [System.Runtime.InteropServices.DllImport("user32.dll")]
    public static extern bool PostMessage(System.IntPtr hwnd, uint message, System.IntPtr wparam, System.IntPtr lparam);
    public static System.IntPtr FindChild(System.IntPtr dialog, string className, int id, string label) {
        System.IntPtr found = System.IntPtr.Zero;
        EnumChildWindows(dialog, (child, state) => {
            var name = new System.Text.StringBuilder(64);
            GetClassName(child, name, name.Capacity);
            if (name.ToString() != className || (id >= 0 && GetDlgCtrlID(child) != id)) return true;
            if (!System.String.IsNullOrEmpty(label)) {
                var text = new System.Text.StringBuilder(256);
                GetWindowText(child, text, text.Capacity);
                if (text.ToString() != label) return true;
            }
            found = child;
            return false;
        }, System.IntPtr.Zero);
        return found;
    }
'
$fixture = @"
import pathlib, sys, tempfile, zipfile
root = pathlib.Path(tempfile.mkdtemp(prefix='bloorar-gui-'))
(root / 'sample.txt').write_text('crimson and graphite', encoding='utf8')
(root / 'source-東京').mkdir()
(root / 'source-東京' / 'gravação.txt').write_bytes(b'selected source folder')
(root / 'destination-東京').mkdir()
with zipfile.ZipFile(root / 'partial.zip', 'w') as archive:
    archive.writestr('good.txt', b'good')
    archive.writestr('bad.txt', b'damaged payload')
path = root / 'partial.zip'
path.write_bytes(path.read_bytes().replace(b'damaged payload', b'Damaged payload', 1))
with zipfile.ZipFile(root / 'slow.zip', 'w') as archive:
    archive.writestr('keep.txt', b'already published')
    with archive.open('long.bin', 'w', force_zip64=True) as stream:
        block = bytes(2**20)
        for _ in range(1536):
            stream.write(block)
print(root)
"@
$scratch = $fixture | python -
if ($LASTEXITCODE -ne 0 -or !$scratch) { throw 'Could not create GUI fixtures' }
$proc = $null

function Wait-For([scriptblock] $Condition, [string] $Label) {
    $timer = [Diagnostics.Stopwatch]::StartNew()
    do {
        try { $result = & $Condition } catch [Windows.Automation.ElementNotAvailableException] { $result = $null }
        if ($result) { return $result }
        Start-Sleep -Milliseconds 20
    } while ($timer.Elapsed.TotalSeconds -lt 12)
    throw "Timed out waiting for $Label"
}
function Find-UI([string] $Name) {
    $condition = [Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty, $Name)
    $window.FindFirst([Windows.Automation.TreeScope]::Descendants, $condition)
}
function Match-UI([string] $Pattern) {
    $elements = $window.FindAll([Windows.Automation.TreeScope]::Descendants, [Windows.Automation.Condition]::TrueCondition)
    foreach ($item in $elements) {
        if ($item.Current.Name -match $Pattern) { return $item }
    }
}
function Press-UI([string] $Name) {
    $el = Wait-For { Find-UI $Name } $Name
    $el.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
}
function Value-UI([string] $Name) {
    $el = Find-UI $Name
    if ($el) { $el.GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern).Current.Value }
}
function Invoke-Picker([string] $Action, [string] $Title, [string] $Field, [string] $Value, [switch] $Cancel, [switch] $Folder) {
    $before = Value-UI $Field
    $byClass = [Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::ClassNameProperty, '#32770')
    Press-UI $Action
    $dialog = Wait-For { $window.FindFirst([Windows.Automation.TreeScope]::Descendants, $byClass) } "owned modal for $Action"
    $native = [IntPtr]$dialog.Current.NativeWindowHandle
    if ($Folder) {
        $null = Wait-For { [BlooRAR.Test.Desktop]::FindChild($native, 'Static', -1, $Title) -ne [IntPtr]::Zero } "folder prompt $Title"
    } elseif ($dialog.Current.Name -ne $Title) { throw "Unexpected dialog title $($dialog.Current.Name)" }
    if (!$Cancel) {
        $editId = if ($Folder) { 14148 } else { 1148 }
        $edit = [BlooRAR.Test.Desktop]::FindChild($native, 'Edit', $editId, $null)
        if ($edit -eq [IntPtr]::Zero -or
            [BlooRAR.Test.Desktop]::SendMessage($edit, 0x000C, [IntPtr]::Zero, $Value) -eq [IntPtr]::Zero) {
            throw "Could not set dialog path field $editId"
        }
    }
    $button = if ($Cancel) { 2 } else { 1 }
    $control = [BlooRAR.Test.Desktop]::FindChild($native, 'Button', $button, $null)
    if ($control -eq [IntPtr]::Zero -or
        ![BlooRAR.Test.Desktop]::PostMessage($control, 0x00F5, [IntPtr]::Zero, [IntPtr]::Zero)) {
        throw "Could not activate dialog button $button"
    }
    $null = Wait-For { !$window.FindFirst([Windows.Automation.TreeScope]::Descendants, $byClass) } "closed modal for $Action"
    $expected = if ($Cancel) { $before } else { $Value }
    $null = Wait-For { (Value-UI $Field) -eq $expected } "picker value for $Field"
}
function Set-UI([string] $Name, [string] $Value) {
    $el = Wait-For { Find-UI $Name } $Name
    $null = (New-Object -ComObject WScript.Shell).AppActivate($proc.Id)
    Start-Sleep -Milliseconds 50
    if ([BlooRAR.Test.Desktop]::GetForegroundWindow() -ne $hwnd) { throw "BlooRAR is not the foreground window" }
    $bounds = $el.Current.BoundingRectangle
    $pointer = [Windows.Forms.Cursor]::Position
    try {
        $null = [BlooRAR.Test.Desktop]::SetCursorPos([int]($bounds.Left + 20), [int]($bounds.Top + $bounds.Height / 2))
        [BlooRAR.Test.Desktop]::mouse_event(2, 0, 0, 0, [UIntPtr]::Zero)
        [BlooRAR.Test.Desktop]::mouse_event(4, 0, 0, 0, [UIntPtr]::Zero)
        Start-Sleep -Milliseconds 50
    } finally { [Windows.Forms.Cursor]::Position = $pointer }
    $escaped = [regex]::Replace($Value, '[+^%~(){}\[\]]', { param($m) '{' + $m.Value + '}' })
    [Windows.Forms.SendKeys]::SendWait('^a' + $escaped)
    try {
        $null = Wait-For {
            $target = Find-UI $Name
            if ($target) { $target.GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern).Current.Value -eq $Value }
        } "field $Name"
    } catch {
        $target = Find-UI $Name
        $observed = if ($target) {
            $target.GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern).Current.Value
        } else { '<field absent>' }
        throw "Input '${Name}' reported '${observed}', expected '${Value}'"
    }
}
function Theme-Pixel {
    $rect = $window.Current.BoundingRectangle
    $bitmap = [Drawing.Bitmap]::new(1, 1)
    try {
        $graphics = [Drawing.Graphics]::FromImage($bitmap)
        try {
            $graphics.CopyFromScreen([int]($rect.Left + 10), [int]($rect.Top + 45), 0, 0, $bitmap.Size)
            $bitmap.GetPixel(0, 0).R
        } finally { $graphics.Dispose() }
    } finally { $bitmap.Dispose() }
}

try {
    $proc = Start-Process -FilePath $Exe -PassThru
    $hwnd = Wait-For { $proc.Refresh(); if ($proc.MainWindowHandle -ne 0) { $proc.MainWindowHandle } } 'BlooRAR window'
    $window = [Windows.Automation.AutomationElement]::FromHandle($hwnd)
    $null = Wait-For { Find-UI 'Auto' } 'initial Auto label'
    Start-Sleep -Milliseconds 350
    Press-UI 'Auto'
    $null = Wait-For { Find-UI 'Light' } 'Light theme'
    Start-Sleep -Milliseconds 150
    $light = Theme-Pixel
    Press-UI 'Light'
    $null = Wait-For { Find-UI 'Dark' } 'Dark theme'
    Start-Sleep -Milliseconds 150
    $dark = Theme-Pixel
    Press-UI 'Dark'
    $null = Wait-For { Find-UI 'Auto' } 'Auto theme'
    Start-Sleep -Milliseconds 150
    $auto = Theme-Pixel
    $theme = Get-ItemPropertyValue 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize' 'AppsUseLightTheme' -ErrorAction SilentlyContinue
    $expected = if ($theme -eq 1) { $light } else { $dark }
    if ($light -lt 200 -or $dark -gt 80 -or $auto -ne $expected) {
        throw "Theme pixels unexpected (Auto=$auto Light=$light Dark=$dark)"
    }
    Write-Output "PASS Auto, Light and Dark labels and background pixels (R=$auto/$light/$dark)"

    $zip = Join-Path $scratch 'made.zip'
    $source = Join-Path $scratch 'sample.txt'
    Set-UI 'ZIP file path' $zip
    Set-UI 'Source or extraction folder' $source
    Press-UI 'Create ZIP'
    $null = Wait-For { Match-UI '^Completed .*Issues: 0$' } 'creation success'
    Press-UI 'Open ZIP'
    $null = Wait-For { Match-UI '^sample.txt.+ B$' } 'archive listing'
    Press-UI 'Verify'
    $null = Wait-For { Match-UI '^Completed .*Issues: 0$' } 'verification success'
    $dest = Join-Path $scratch 'out'
    Set-UI 'Source or extraction folder' $dest
    Press-UI 'Extract'
    $null = Wait-For { Match-UI '^Completed .*Issues: 0$' } 'extraction success'
    $null = Wait-For { Test-Path -LiteralPath (Join-Path $dest 'sample.txt') } 'extracted file'
    if ((Get-FileHash (Join-Path $dest 'sample.txt')).Hash -ne (Get-FileHash $source).Hash) { throw 'Extracted bytes differ' }
    Write-Output 'PASS EN-US path entry, create, open/list, verify and extract with matching SHA-256'

    if ($NativePickers) {
        Invoke-Picker 'Browse ZIP' 'Choose a ZIP archive' 'ZIP file path' $zip -Cancel
        Invoke-Picker 'Browse ZIP' 'Choose a ZIP archive' 'ZIP file path' (Join-Path $scratch 'partial.zip')
        Invoke-Picker 'Source file' 'Choose a source file' 'Source or extraction folder' $source
        $folder = Join-Path $scratch 'source-東京'
        Invoke-Picker 'Source folder' 'Choose a source folder' 'Source or extraction folder' $folder -Folder
        $selectedZip = Join-Path $scratch 'folder.zip'
        Set-UI 'ZIP file path' $selectedZip
        Press-UI 'Create ZIP'
        $null = Wait-For { (Test-Path -LiteralPath $selectedZip) -and (Match-UI '^Completed .*Issues: 0$') } 'selected folder archived'
        $target = Join-Path $scratch 'destination-東京'
        Invoke-Picker 'Destination folder' 'Choose an extraction folder' 'Source or extraction folder' $target -Folder
        Press-UI 'Extract'
        $pickedFile = Join-Path $target 'source-東京/gravação.txt'
        $null = Wait-For { (Test-Path -LiteralPath $pickedFile) -and (Match-UI '^Completed .*Issues: 0$') } 'selected destination extracted'
        if ((Get-FileHash -LiteralPath $pickedFile).Hash -ne (Get-FileHash -LiteralPath (Join-Path $folder 'gravação.txt')).Hash) {
            throw 'Picker round-trip bytes differ'
        }
        Write-Output 'PASS native ZIP and source file selection, Unicode source and destination folders, cancellation and ZIP round-trip'
    }

    Press-UI 'PT-BR'
    $null = Wait-For { Find-UI 'EN-US' } 'Portuguese settings'
    if ($NativePickers) {
        Invoke-Picker 'Selecionar ZIP' 'Selecione um arquivo ZIP' 'Caminho do ZIP' '' -Cancel
    }
    Set-UI 'Caminho do ZIP' (Join-Path $scratch 'partial.zip')
    $partial = Join-Path $scratch 'partial'
    Set-UI 'Origem ou pasta de extração' $partial
    Press-UI 'Extrair'
    $null = Wait-For { Match-UI '^Operação incompleta.*Ocorrências: 1$' } 'Portuguese failure status'
    $null = Wait-For { Find-UI 'Os arquivos já extraídos permanecem no destino.' } 'partial extraction message'
    $files = @(Get-ChildItem -LiteralPath $partial -Force)
    if ($files.Count -ne 1 -or $files[0].Name -ne 'good.txt') { throw 'Partial output incorrect' }
    Write-Output 'PASS PT-BR controls and partial-failure report, intact output and damaged temp removed'

    Set-UI 'Caminho do ZIP' (Join-Path $scratch 'slow.zip')
    $cancelled = Join-Path $scratch 'cancelled'
    Set-UI 'Origem ou pasta de extração' $cancelled
    Press-UI 'Extrair'
    $null = Wait-For { Match-UI '^Processando.* [1-9][0-9]* / [0-9]+ B$' } 'running decode progress'
    $null = Wait-For { (Test-Path -LiteralPath (Join-Path $cancelled 'keep.txt')) -and
        (Get-ChildItem -LiteralPath $cancelled -Filter '.bloorar-*.tmp' -Force) } 'published member and active temporary'
    Press-UI 'Cancelar'
    $null = Wait-For { Find-UI 'Operação cancelada' } 'cancelled result'
    $remaining = @(Get-ChildItem -LiteralPath $cancelled -Force)
    if ($remaining.Count -ne 1 -or $remaining[0].Name -ne 'keep.txt' -or
        [IO.File]::ReadAllText((Join-Path $cancelled 'keep.txt')) -ne 'already published') {
        throw "Cancellation left unexpected output: $($remaining.Name -join ', ')"
    }
    Write-Output 'PASS PT-BR cancellation preserves the member published before cancellation and removes the active temp'
    Press-UI 'EN-US'
    $null = Wait-For { Find-UI 'ZIP file path' } 'restored EN-US controls'
} finally {
    if ($proc -and !$proc.HasExited) {
        $null = $proc.CloseMainWindow()
        if (!$proc.WaitForExit(5000)) {
            $proc.Kill()
            $proc.WaitForExit()
            Write-Warning 'GUI needed forced cleanup after the test.'
        }
    }
    $cleanup = 'import pathlib,shutil,sys,tempfile; p=pathlib.Path(sys.argv[1]).resolve(); assert p.parent == pathlib.Path(tempfile.gettempdir()).resolve() and p.name.startswith("bloorar-gui-"); shutil.rmtree(p)'
    python -c $cleanup $scratch
}
