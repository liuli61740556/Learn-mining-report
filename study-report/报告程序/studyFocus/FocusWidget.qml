import QtQuick
import Quickshell
import Quickshell.Io
import qs.Common
import qs.DCommon.Widgets
import qs.Modules.Plugins
import qs.Services
import qs.Widgets as Widgets

PluginComponent {
    id: root
    pluginId: "studyFocus"
    pluginService: PluginService
    property var snapshot: ({mode:"idle", elapsed:0, since:0})
    property double now: Date.now()
    readonly property bool activeTimer: snapshot.mode === "running"
    readonly property bool pausedTimer: snapshot.mode === "paused"
    readonly property bool showTime: pluginData?.showTime ?? false
    readonly property bool numbersVisible: showTime && effectiveVisible && (activeTimer || pausedTimer)
    onNumbersVisibleChanged: if (numbersVisible) now = Date.now()
    function elapsedText(at) {
        const s = Math.floor(Math.max(0, snapshot.elapsed + (activeTimer ? (at/1000 - snapshot.since) : 0)))
        const pad = x => String(x).padStart(2, "0")
        return (s >= 3600 ? pad(Math.floor(s/3600)) + ":" : "") + pad(Math.floor(s/60)%60) + ":" + pad(s%60)
    }
    FileView {
        id: stateFile
        path: (Quickshell.env("XDG_DATA_HOME") || (Quickshell.env("HOME") + "/.local/share")) + "/study-focus/bar.json"
        watchChanges: true
        onFileChanged: reload()
        onLoaded: {
            try {
                root.now = Date.now()
                root.snapshot = JSON.parse(text())
            } catch (err) { console.warn("studyFocus could not read timer state") }
        }
    }
    Timer {
        interval: 1000
        repeat: true
        running: root.activeTimer && root.numbersVisible
        onTriggered: root.now = Date.now()
    }
    pillClickAction: () => Quickshell.execDetached(["/usr/bin/gtk-launch", "local.maen.StudyFocus"])
    function openActions() {
        const anchor = root.pillAnchor()
        if (!anchor?.screen) return
        const vertical = root.isVertical
        actions.openFromBar({
            screen: anchor.screen,
            x: anchor.trigger.x + (vertical ? 0 : anchor.trigger.width / 2),
            y: anchor.trigger.y + (vertical ? anchor.trigger.width / 2 : 0),
            isVertical: vertical,
            edge: root.axis?.edge ?? "top"
        })
    }
    pillRightClickAction: () => root.openActions()
    function toggleTime() {
        root.pluginService.savePluginData(root.pluginId, "showTime", !root.showTime)
    }
    function hideIcon() {
        actions.hide()
        root.setVisibilityOverride(false)
    }
    Widgets.DContextMenu {
        id: actions
        layerNamespace: "dms:study-focus-menu"
        minMenuWidth: 206
        keyboardNavigable: true
        onBackdropRightClicked: hide()
        menuItems: [
            {type: "item", icon: "timer", text: "隐藏图标", trailingIcon: "visibility_off", action: () => root.hideIcon()},
            {type: "separator"},
            {type: "item", icon: root.showTime ? "check_box" : "check_box_outline_blank", text: "显示计时", action: () => root.toggleTime()},
            {type: "separator"},
            {type: "item", icon: "logout", text: root.activeTimer ? "退出（暂停并保留）" : "退出",
             action: () => Quickshell.execDetached(["/usr/bin/python", Quickshell.env("HOME") + "/.local/share/study-focus/app/专注记录.py", "--quit"])}
        ]
    }
    horizontalBarPill: Component {
        Row {
            spacing: 5
            DIcon {
                anchors.verticalCenter: parent.verticalCenter
                name: root.pausedTimer ? "pause_circle" : "timer"
                size: root.iconSize > 0 ? root.iconSize : Theme.iconSizeSmall
                color: root.activeTimer ? Theme.primary : Theme.surfaceText
            }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                visible: root.numbersVisible
                text: root.numbersVisible ? root.elapsedText(root.now) : ""
                font.family: "monospace"
                font.pixelSize: 14
                color: root.activeTimer ? Theme.primary : Theme.surfaceText
            }
        }
    }
    verticalBarPill: Component {
        DIcon {
            name: root.pausedTimer ? "pause_circle" : "timer"
            size: root.iconSize > 0 ? root.iconSize : Theme.iconSizeSmall
            color: root.activeTimer ? Theme.primary : Theme.surfaceText
        }
    }
    IpcHandler {
        target: "study-focus"
        function menu(): string {
            root.pillRightClickAction()
            return actions.openState ? "open" : "closed"
        }
        function dismiss(): string {
            actions.hide()
            return "closed"
        }
        function status(): string { return root.snapshot.mode + " " + root.elapsedText(Date.now()) }
        function display(): string {
            return !root.effectiveVisible ? "hidden" : root.numbersVisible ? "timer" : "icon"
        }
        function setDisplay(mode: string): string {
            if (mode === "hidden") root.hideIcon()
            else if (mode === "timer" || mode === "icon") {
                if ((mode === "timer") !== root.showTime) root.toggleTime()
                root.setVisibilityOverride(true)
            } else return "expected hidden, timer or icon"
            return mode
        }
    }
}
