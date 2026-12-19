# 学习报告与专注记录

本目录在 [Jarrett Ye 的 Japanese Mining Report](https://github.com/L-M-Sherlock/japanese-mining-report) 上增加多学科报告、本地计时器及静态展示页。原项目脚本仍在仓库根目录的 scripts 下。使用 Python 3.10+，系统需要有 Asia/Shanghai 时区数据。D3 的许可见 报告程序/D3-LICENSE。

## 生成本地报告

在本目录运行以下命令。先按自己的牌组路径修改分类规则，设置 ANKI_DB 指向桌面版 Anki 同步后的数据库文件。更新器只读数据库，统计现存卡片对应的有效作答。

```sh
cp 分类规则.example.json 分类规则.json
export ANKI_DB="/path/to/collection.anki2"
python3 更新报告.py --once
```

打开学习报告.html 查看，使用 --open 生成后自动打开，--watch 每三小时生成一次。由桌面启动计时器时需要在桌面会话中同样设置 ANKI_DB。预制词库只参与学习与复习。语言按笔记去重，按标签「动漫::作品名」识别来源，设置可覆盖。计算机按卡片计数，答题时间单列。手动记录的同语言同日复习总时长覆盖自动答题时间。时长采用上海自然日，挖词与新学遵循 Anki 换日。

## 可选的 Linux 计时器

需要 Python PyGObject、GTK 4 和 libadwaita。运行 python3 专注记录.py。支持暂停、补录、编辑、标签，以及从 DMS 数字健康读取 asbplayer 独立窗口的每日汇总。数据默认放在 ~/.local/share/study-focus。前台时间可能包含暂停，分配前可扣除。状态栏插件针对 DMS 2.1.2。要使用插件，先在本目录运行

```sh
mkdir -p ~/.local/share/study-focus ~/.config/dms/plugins ~/.local/share/applications
ln -s "$PWD" ~/.local/share/study-focus/app
ln -s "$PWD/报告程序/studyFocus" ~/.config/dms/plugins/studyFocus
printf '%s\n' '[Desktop Entry]' 'Type=Application' 'Name=专注记录' "Exec=/usr/bin/python \"$PWD/专注记录.py\"" 'Icon=alarm-symbolic' 'Terminal=false' > ~/.local/share/applications/local.maen.StudyFocus.desktop
```

在 DMS 插件设置启用 studyFocus 并添加到状态栏。已有同名入口请先备份。计时使用本地时间戳，无需后台服务。

## 可选的公开展示页

在生成本地报告后运行 python3 生成公开版.py dist。只发布 dist 内的 index.html 和 analyze.html。公开版含每日汇总，访客可以自行载入本地 HTML。默认不公布作品名和具体学科标签，可手动新建 公开范围.json 指定公开映射。

```json
{"subjects":{"Computer Science":"计算机"},"works":{"动漫":["示例作品"]}}
```

检查生成文件后再发布。完整学习报告、数据库、个人分类和导出的规则包含私人信息，请留在本机。浏览器本地手动覆盖不会自动写入公开版。
