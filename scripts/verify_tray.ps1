# Find and click the CursorisKey tray icon, and find its taskbar button.
#
# Prints one JSON object: {tray_found, tray_invoked, taskbar_button, note}.
# Read-only except for the one click on the app's own tray icon.

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes

function Get-Desktop {
    [System.Windows.Automation.AutomationElement]::RootElement
}

function Find-ByClass($parent, [string]$className) {
    $cond = New-Object System.Windows.Automation.PropertyCondition(
        [System.Windows.Automation.AutomationElement]::ClassNameProperty, $className)
    return $parent.FindFirst([System.Windows.Automation.TreeScope]::Descendants, $cond)
}

function Find-ByName($parent, [string]$name) {
    $cond = New-Object System.Windows.Automation.PropertyCondition(
        [System.Windows.Automation.AutomationElement]::NameProperty, $name)
    return $parent.FindFirst([System.Windows.Automation.TreeScope]::Descendants, $cond)
}

function Invoke-Element($element) {
    $pattern = $element.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern)
    $pattern.Invoke()
}

$result = [ordered]@{
    tray_found    = $false
    tray_invoked  = $false
    taskbar_button = $false
    note          = ""
    tray_buttons  = @()
    taskbar_buttons = @()
}

$desktop = Get-Desktop
$tray = Find-ByClass $desktop "Shell_TrayWnd"
if ($null -eq $tray) {
    $result.note = "no Shell_TrayWnd: this session has no taskbar"
    $result | ConvertTo-Json -Compress
    exit 0
}

# The taskbar button for the app's window.
$tasks = Find-ByClass $tray "MSTaskSwWClass"
if ($null -ne $tasks) {
    $button = Find-ByName $tasks "CursorisKey"
    if ($null -eq $button) {
        # The window's button carries the window title; try a prefix search.
        $all = $tasks.FindAll([System.Windows.Automation.TreeScope]::Descendants,
            [System.Windows.Automation.Condition]::TrueCondition)
        foreach ($item in $all) {
            if ($item.Current.Name -like "CursorisKey*") { $button = $item; break }
        }
    }
    if ($null -ne $button) { $result.taskbar_button = $true }
    foreach ($item in $all) {
        if ($item.Current.Name -and $result.taskbar_buttons.Count -lt 12) {
            $result.taskbar_buttons += $item.Current.Name
        }
    }
}

# The tray icon. It may sit in the notification area or in the overflow flyout.
$icon = $null
$area = Find-ByClass $tray "TrayNotifyWnd"
if ($null -ne $area) {
    $icon = Find-ByName $area "CursorisKey"
    $seen = $area.FindAll([System.Windows.Automation.TreeScope]::Descendants,
        [System.Windows.Automation.Condition]::TrueCondition)
    foreach ($item in $seen) {
        if ($item.Current.Name -and $result.tray_buttons.Count -lt 20) {
            $result.tray_buttons += $item.Current.Name
        }
    }
}
if ($null -eq $icon) {
    $chevron = Find-ByName $tray "Notification Chevron"
    if ($null -ne $chevron) {
        try { Invoke-Element $chevron; Start-Sleep -Milliseconds 700 } catch { }
        $overflow = Find-ByClass $desktop "NotifyIconOverflowWindow"
        if ($null -ne $overflow) { $icon = Find-ByName $overflow "CursorisKey" }
        if ($null -eq $icon) { $icon = Find-ByName $desktop "CursorisKey" }
        if ($null -ne $icon) {
            # Close the flyout again so it does not cover the app window.
            try { Invoke-Element $chevron } catch { }
        }
    }
}
if ($null -ne $icon) {
    $result.tray_found = $true
    try {
        Invoke-Element $icon
        $result.tray_invoked = $true
    } catch {
        $result.note = "tray icon found but could not be clicked: $($_.Exception.Message)"
    }
} elseif ($result.note -eq "") {
    $result.note = "the shell shows no tray icon named CursorisKey"
}

$result | ConvertTo-Json -Compress
