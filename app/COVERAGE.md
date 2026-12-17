# 原文模块覆盖表
> 这张表是脚本算出来的，跑 `python -u -X utf8 _study/tmp60/_cov60.py` 重新生成；别手改，改了下次跑就没了。

这张表只回答一件事：**原文的代码，复刻碰过多少、还差多少。**它和 `MECHANICS.md`（记数值从哪来）、`REMAINING.md`（记还剩什么）放在一起看。

**进度：已复刻 153 / 181 = 84.5%，按体量算 67.4%；没到「已复刻」的还有 28 个，占体量 32.6%。**（第 181 轮重算；上次数于第 180 轮）
其中 **27 个、452.6 KB 按用户要求暂缓**（AI 助手那一层，第 158 轮起先不做）；扣掉它，真正待办的是 **1 个、863.8 KB**。

**一句话说清走到哪：** 原文 181 个模块里，153 个已经照着重做过——窗口、编辑器、连机器人、监控面板、AI 面板这些都在，`python -u -X utf8 main.py` 起得来，`--screenshot` 截图 1400×880 也对得上；0 个做了一半（没有）；1 个读过数值、还没变成代码；剩下 27 个这次扫描没找到引用——不是没读，是有的功能整块写进了别的文件、没写模块名，要一个个核对。下一步就在那 27 个里挑还没做的接着补（其中 27 个全是按你要求暂缓的 AI 那一层，真正剩的是 1 个自动生成的图标资源表）。

## 一、怎么数出来的
- 行数不是估的：原文是 PyInstaller 打包，业务代码全在包里的 `PYZ` 中，`app/` 下一共 **181** 个模块（`.pyc`），本表一行一个，一个不多一个不少。
- 每个模块只给一种标签（共 4 种），判据是**有没有引用**，不是印象：
  - **已复刻**：复刻自己的 `.py` 里点了这个模块的名字（写成 `app/ui/…py`、或 `ui/…py`、或只有一处用到它时只写文件名）。意思是复刻里有一段代码是从它来的。
  - **部分**：同样点了名，但那个模块里的功能只做了一部分——差的每一条都写在明细表的最后一列（都是把原文的函数名与复刻的代码两边读过之后写的）。
  - **已读未复刻**：复刻没点名，但 `MECHANICS.md` 或 `mechanics.json` 的 `source` 里点了它——读过、抠过数值，还没变成复刻的代码。
  - **未找到引用**：上面两处都翻过了都没有。**这只说明本次扫描没找到引用**，不代表原文这个模块没人读过——有的功能是整块复刻进别的文件里，只是没写模块名。表里带了「关键词」一列，就是这个用途：复刻源码里出现过这个词的，先去那边核对。
- 「体量」是那个 `.pyc` 的字节数，用来看剩下多重的活，不是行数。
- 「数值条数」是 `mechanics.json` 里 `source` 指着它的行数，越多说明抠得越细。
- 扫描范围写死在脚本里：复刻的 99 个顶层 `.py`、`MECHANICS.md` 全文、`mechanics.json` 的 5662 条。没扫 `CHANGELOG.md`（那是过程记录，不算证据）。

## 二、一眼看完

| 标签 | 模块数 | 占 181 | 体量 | 占体量 |
| --- | --- | --- | --- | --- |
| 已复刻 | 153 | 84.5% | 2721.3 KB | 67.4% |
| 部分 | 0 | 0.0% | 0.0 KB | 0.0% |
| 已读未复刻 | 1 | 0.6% | 863.8 KB | 21.4% |
| 未找到引用 | 27 | 14.9% | 452.6 KB | 11.2% |
| 合计 | 181 | 100% | 4037.7 KB | 100% |

按原文三个目录：

| 目录 | 模块 | 已复刻 | 部分 | 已读未复刻 | 未找到引用 |
| --- | --- | --- | --- | --- | --- |
| `core/` | 82 | 68 | 0 | 0 | 14 |
| `ui/` | 97 | 84 | 0 | 0 | 13 |
| `resources/` | 2 | 1 | 0 | 1 | 0 |

## 三、已复刻（153 个）

| 模块 | 体量 | 数值条数 | 复刻里引用它的文件 |
| --- | --- | --- | --- |
| `core/agent_settings.py` | 21.4 KB | 2 | `agentpanel.py` |
| `core/app_paths.py` | 12.5 KB | 60 | `apppaths.py`、`transfer.py` |
| `core/asbn/__init__.py` | 0.3 KB | 0 | `asbnpackage.py` |
| `core/asbn/applications.py` | 59.5 KB | 34 | `asbnapplications.py` |
| `core/asbn/attributes.py` | 9.6 KB | 43 | `asbnmodels.py`、`attributes.py`、`lsfile.py`、`validator.py` |
| `core/asbn/controls.py` | 23.8 KB | 0 | `asbncontrols.py`、`validator.py` |
| `core/asbn/data.py` | 50.9 KB | 26 | `asbndata.py` |
| `core/asbn/equipment.py` | 49.9 KB | 0 | `asbnequipment.py`、`validator.py` |
| `core/asbn/expressions.py` | 35.8 KB | 0 | `asbnexpressions.py`、`validator.py` |
| `core/asbn/io.py` | 34.9 KB | 0 | `asbnio.py`、`validator.py` |
| `core/asbn/lexer.py` | 32.7 KB | 40 | `asbnlexer.py`、`programcalls.py` |
| `core/asbn/models.py` | 3.2 KB | 29 | `asbnmodels.py`、`editor.py`、`panels.py`、`validator.py` |
| `core/asbn/motion.py` | 27.1 KB | 0 | `asbnmotion.py`、`validator.py` |
| `core/asbn/motion_options.py` | 50.1 KB | 0 | `asbnmotionoptions.py`、`validator.py` |
| `core/asbn/parameters.py` | 12.8 KB | 110 | `asbnparameters.py`、`asbnparserbase.py`、`asbnvision.py`、`validator.py` |
| `core/asbn/parser.py` | 19.9 KB | 107 | `asbncontrols.py`、`asbnmotion.py`、`asbnparser.py`、`validator.py` |
| `core/asbn/parser_base.py` | 34.2 KB | 2 | `asbnparameters.py`、`asbnparserbase.py`、`attributes.py` |
| `core/asbn/positions.py` | 21.0 KB | 130 | `asbnparserbase.py`、`asbnpositions.py`、`validator.py` |
| `core/asbn/program_calls.py` | 26.9 KB | 40 | `asbnprogramcalls.py` |
| `core/asbn/rules.py` | 6.3 KB | 85 | `asbnmotion.py`、`asbnparser.py`、`asbnresources.py`、`asbnrules.py`、`attributes.py`、`validator.py` |
| `core/asbn/validation.py` | 27.2 KB | 79 | `asbnvalidation.py`、`validator.py` |
| `core/asbn/vision_tracking.py` | 22.5 KB | 0 | `asbnvision.py`、`validator.py` |
| `core/asbn/welding.py` | 48.4 KB | 25 | `asbnwelding.py` |
| `core/asbn_kernel.py` | 2.1 KB | 13 | `asbnkernel.py` |
| `core/background_image_cache.py` | 3.8 KB | 0 | `bgcache.py` |
| `core/completion.py` | 15.8 KB | 38 | `alarmcomments.py`、`completion_items.py`、`editor.py`、`macros.py`、`navigation.py`、`validator.py` |
| `core/config.py` | 3.8 KB | 40 | `apppaths.py`、`config.py`、`device.py`、`editor.py`、`mainwindow.py` |
| `core/constants.py` | 0.7 KB | 4 | `alarmcomments.py`、`config.py`、`lsfile.py`、`navigation.py`、`newfile.py`、`progdiff.py`、`welcome.py` |
| `core/controllers/active_program.py` | 11.2 KB | 0 | `agentremote.py` |
| `core/controllers/agent_remote_operations.py` | 11.0 KB | 0 | `agentremote.py` |
| `core/controllers/batch_operations.py` | 6.3 KB | 0 | `batchops.py`、`mainwindow.py` |
| `core/controllers/file_controller.py` | 34.8 KB | 0 | `lsfile.py` |
| `core/controllers/save_operations.py` | 16.5 KB | 0 | `mainwindow.py`、`saveroute.py`、`transfer.py` |
| `core/controllers/sync_controller.py` | 16.2 KB | 8 | `editor.py`、`macros.py`、`mainwindow.py`、`programs.py` |
| `core/controllers/upload_operations.py` | 28.4 KB | 0 | `mainwindow.py` |
| `core/controllers/upload_text.py` | 11.4 KB | 0 | `device.py`、`uploadtext.py` |
| `core/crash_handler.py` | 11.2 KB | 0 | `crashhandler.py`、`main.py` |
| `core/device_manager.py` | 8.3 KB | 0 | `device.py` |
| `core/fanuc/errall_parser.py` | 19.4 KB | 0 | `erralllog.py` |
| `core/fanuc/fanuc_webserver_tool.py` | 8.9 KB | 0 | `fanuc_registers.py`、`fanucweb.py` |
| `core/fanuc/io_operations.py` | 5.5 KB | 0 | `fanuc_registers.py`、`fanucweb.py` |
| `core/fanuc/program_operations.py` | 14.1 KB | 16 | `device.py`、`fanucprograms.py`、`macros.py`、`programs.py` |
| `core/fanuc/register_operations.py` | 34.3 KB | 7 | `fanuc_registers.py` |
| `core/fanuc/robot_status_operations.py` | 22.5 KB | 0 | `fanuc_status.py` |
| `core/formatter.py` | 6.5 KB | 41 | `formatter.py` |
| `core/ftp_utils.py` | 7.3 KB | 2 | `device.py` |
| `core/logger.py` | 10.8 KB | 43 | `applog.py` |
| `core/ls_parser.py` | 4.0 KB | 13 | `editor.py`、`lsfile.py` |
| `core/monitor_token.py` | 3.5 KB | 29 | `monitortoken.py` |
| `core/monitor_variables.py` | 6.6 KB | 18 | `monitoritems.py`、`panels.py` |
| `core/network_utils.py` | 0.6 KB | 0 | `device.py` |
| `core/program_calls.py` | 2.9 KB | 14 | `programcalls.py` |
| `core/program_comparison.py` | 23.6 KB | 48 | `progdiff.py`、`uploadtext.py` |
| `core/release_notes.py` | 10.1 KB | 0 | `mainwindow.py`、`releasenotes.py` |
| `core/syntax_validator.py` | 26.8 KB | 30 | `asbnmodels.py`、`validator.py` |
| `core/update_package.py` | 4.8 KB | 31 | `updatepackage.py`、`updater.py` |
| `core/updater.py` | 34.5 KB | 17 | `mainwindow.py`、`releasenotes.py` |
| `core/utils.py` | 7.6 KB | 116 | `fileutils.py`、`mainwindow.py` |
| `core/workers/active_program_worker.py` | 4.7 KB | 0 | `activeprogramworker.py` |
| `core/workers/device_connect_worker.py` | 8.8 KB | 0 | `device.py`、`devicedlg.py` |
| `core/workers/ftp_worker.py` | 30.6 KB | 7 | `agentremote.py` |
| `core/workers/monitor_worker.py` | 4.8 KB | 0 | `monitorworker.py`、`panels.py` |
| `core/workers/monitor_write_worker.py` | 3.2 KB | 0 | `monitorworker.py` |
| `core/workers/port_scan_utils.py` | 20.6 KB | 0 | `portscanner.py` |
| `core/workers/port_scanner_worker.py` | 28.5 KB | 0 | `portscanner.py` |
| `core/workers/program_call_search_worker.py` | 7.8 KB | 1 | `callsearch.py`、`programcalls.py` |
| `core/workers/rename_worker.py` | 6.1 KB | 0 | `mainwindow.py`、`transfer.py` |
| `core/workspace_memory.py` | 5.4 KB | 7 | `session.py` |
| `resources/icon/icons.py` | 1.2 KB | 28 | `callpanel.py`、`icons.py` |
| `ui/batch_upload_dialog.py` | 35.4 KB | 32 | `transfer.py`、`uploaddlg.py` |
| `ui/code_editor.py` | 43.9 KB | 21 | `editor.py`、`theme.py` |
| `ui/components/agent_message_bubble.py` | 24.7 KB | 0 | `agentpanel.py`、`theme.py` |
| `ui/components/agent_message_widgets.py` | 4.6 KB | 0 | `agentpanel.py` |
| `ui/components/agent_model_settings_panel.py` | 20.2 KB | 0 | `agentpanel.py` |
| `ui/components/agent_panel.py` | 62.9 KB | 1 | `agentpanel.py`、`panels.py`、`theme.py` |
| `ui/components/agent_panel_parts/message_view.py` | 32.9 KB | 0 | `agentpanel.py` |
| `ui/components/agent_panel_parts/sessions.py` | 24.0 KB | 0 | `agentpanel.py`、`agentsessions.py` |
| `ui/components/agent_process_widget.py` | 41.3 KB | 0 | `agentprocesswidget.py` |
| `ui/components/agent_text_context_menu.py` | 5.4 KB | 0 | `agentpanel.py`、`agenttextmenu.py` |
| `ui/components/editor/__init__.py` | 0.4 KB | 0 | `editorpackage.py` |
| `ui/components/editor/diagnostics_panel.py` | 11.3 KB | 17 | `panels.py`、`theme.py` |
| `ui/components/editor/editor_manager.py` | 10.4 KB | 19 | `editor.py`、`editormanager.py` |
| `ui/components/editor/editor_manager_context_menu_mixin.py` | 17.4 KB | 0 | `editor.py`、`mainwindow.py` |
| `ui/components/editor/editor_manager_navigation_mixin.py` | 13.1 KB | 0 | `editornavigation.py` |
| `ui/components/editor/editor_manager_tabs_mixin.py` | 40.5 KB | 2 | `editortabsmixin.py` |
| `ui/components/editor/editor_page.py` | 40.0 KB | 0 | `editor.py`、`mainwindow.py`、`pagebar.py` |
| `ui/components/editor/editor_workspace.py` | 54.1 KB | 0 | `editor.py`、`editorpackage.py`、`navigation.py` |
| `ui/components/editor/navigation_history.py` | 6.6 KB | 0 | `navigation.py` |
| `ui/components/editor/program_document.py` | 26.9 KB | 0 | `lsfile.py` |
| `ui/components/editor/tab_lifecycle.py` | 3.6 KB | 0 | `tablifecycle.py` |
| `ui/components/editor/workspace_utils.py` | 2.2 KB | 0 | `session.py` |
| `ui/components/file_explorer.py` | 46.1 KB | 8 | `mainwindow.py`、`navigation.py`、`panels.py` |
| `ui/components/file_explorer_context_menu.py` | 7.3 KB | 2 | `panels.py` |
| `ui/components/find_replace_bar.py` | 15.8 KB | 0 | `editor.py` |
| `ui/components/loading_dialog.py` | 12.1 KB | 0 | `loadingdialog.py` |
| `ui/components/monitor_parts/__init__.py` | 0.1 KB | 0 | `monitorparts.py`、`panels.py` |
| `ui/components/monitor_parts/monitor_controller.py` | 50.0 KB | 0 | `mainwindow.py`、`panels.py` |
| `ui/components/monitor_parts/monitor_panel.py` | 24.9 KB | 0 | `mainwindow.py`、`panels.py`、`theme.py` |
| `ui/components/monitor_parts/monitor_slot_widget.py` | 32.4 KB | 0 | `monitortoken.py`、`panels.py` |
| `ui/components/monitor_parts/monitor_variable_dialog.py` | 9.5 KB | 0 | `monitoritems.py` |
| `ui/components/monitor_parts/monitor_variable_management.py` | 8.8 KB | 0 | `mainwindow.py`、`monitoritems.py` |
| `ui/components/new_file_dialog.py` | 6.7 KB | 0 | `lsfile.py`、`newfile.py` |
| `ui/components/program_call_panel.py` | 19.2 KB | 3 | `callpanel.py`、`programcalls.py` |
| `ui/components/quick_open.py` | 23.3 KB | 64 | `quickopen.py` |
| `ui/components/search_panel.py` | 23.4 KB | 0 | `panels.py` |
| `ui/components/status_bar.py` | 7.9 KB | 21 | `mainwindow.py`、`theme.py` |
| `ui/components/title_bar.py` | 2.7 KB | 0 | `mainwindow.py` |
| `ui/components/toolbar.py` | 34.8 KB | 8 | `guide.py`、`helpdialogs.py`、`mainwindow.py` |
| `ui/components/tooltip_utils.py` | 4.2 KB | 0 | `theme.py`、`tooltiputils.py` |
| `ui/components/welcome_page.py` | 18.8 KB | 0 | `editor.py`、`welcome.py` |
| `ui/device_dialog.py` | 34.1 KB | 38 | `device.py`、`devicedlg.py` |
| `ui/editor_parts/completer_delegate.py` | 5.0 KB | 0 | `completion_items.py`、`editor.py` |
| `ui/editor_parts/completion_context.py` | 2.2 KB | 12 | `navigation.py` |
| `ui/editor_parts/line_number_area.py` | 2.7 KB | 0 | `editor.py` |
| `ui/editor_parts/mixins/auto_comment_mixin.py` | 7.8 KB | 0 | `alarmcomments.py`、`editor.py` |
| `ui/editor_parts/mixins/background_mixin.py` | 9.1 KB | 0 | `editor.py` |
| `ui/editor_parts/mixins/block_match_mixin.py` | 8.0 KB | 0 | `editor.py` |
| `ui/editor_parts/mixins/completion_mixin.py` | 31.1 KB | 13 | `completion_items.py`、`editor.py`、`snippet_parser.py` |
| `ui/editor_parts/mixins/edit_action_mixin.py` | 19.0 KB | 0 | `editor.py`、`monitortoken.py` |
| `ui/editor_parts/mixins/folding_mixin.py` | 22.4 KB | 0 | `editor.py`、`navigation.py` |
| `ui/editor_parts/mixins/indent_guide_mixin.py` | 12.1 KB | 0 | `editor.py`、`theme.py` |
| `ui/editor_parts/mixins/line_number_mixin.py` | 8.9 KB | 0 | `editor.py` |
| `ui/editor_parts/mixins/navigation_mixin.py` | 28.3 KB | 21 | `editor.py`、`mainwindow.py`、`navigation.py` |
| `ui/editor_parts/mixins/search_mixin.py` | 14.2 KB | 0 | `editor.py` |
| `ui/editor_parts/mixins/syntax_mixin.py` | 10.0 KB | 0 | `editor.py` |
| `ui/editor_parts/mixins/user_alarm_mixin.py` | 9.4 KB | 0 | `alarmcomments.py`、`editor.py` |
| `ui/editor_parts/navigation_context.py` | 9.2 KB | 0 | `editor.py`、`navigation.py` |
| `ui/editor_parts/snippet_parser.py` | 2.8 KB | 0 | `snippet_parser.py` |
| `ui/feedback_dialog.py` | 10.0 KB | 21 | `feedback.py`、`mainwindow.py` |
| `ui/highlighter.py` | 11.9 KB | 0 | `editor.py` |
| `ui/main_window.py` | 10.8 KB | 0 | `mainwindow.py` |
| `ui/main_window_parts/batch_upload.py` | 18.2 KB | 0 | `mainwindow.py`、`transfer.py` |
| `ui/main_window_parts/dropped_paths.py` | 12.5 KB | 0 | `droppedpaths.py`、`editor.py` |
| `ui/main_window_parts/dropped_paths_dialog.py` | 5.1 KB | 0 | `droppedpaths.py` |
| `ui/main_window_parts/mainwindow_device.py` | 9.9 KB | 0 | `device.py`、`mainwindow.py` |
| `ui/main_window_parts/mainwindow_file_action.py` | 37.7 KB | 0 | `editor.py`、`mainwindow.py`、`navigation.py`、`panels.py` |
| `ui/main_window_parts/mainwindow_layout.py` | 50.3 KB | 0 | `agentpanel.py`、`mainwindow.py`、`panels.py` |
| `ui/main_window_parts/mainwindow_program_calls.py` | 14.5 KB | 0 | `callsearch.py`、`mainwindow.py` |
| `ui/main_window_parts/mainwindow_quick_open.py` | 13.3 KB | 0 | `mainwindow.py`、`quickopen.py` |
| `ui/main_window_parts/mainwindow_startup.py` | 9.8 KB | 0 | `mainwindow.py`、`startup.py` |
| `ui/main_window_parts/mainwindow_sync.py` | 38.0 KB | 4 | `editor.py`、`macros.py`、`mainwindow.py` |
| `ui/main_window_parts/mainwindow_workspace_memory.py` | 25.9 KB | 0 | `mainwindow.py`、`session.py` |
| `ui/main_window_parts/remote_open.py` | 7.3 KB | 0 | `mainwindow.py`、`remoteopen.py` |
| `ui/port_scanner_dialog.py` | 13.3 KB | 41 | `portscanner.py` |
| `ui/program_diff_dialog.py` | 31.5 KB | 54 | `progdiffdialog.py` |
| `ui/program_diff_rendering.py` | 5.6 KB | 17 | `progdiff.py` |
| `ui/rename_dialog.py` | 13.2 KB | 1 | `panels.py` |
| `ui/save_format_dialog.py` | 4.1 KB | 37 | `mainwindow.py`、`saveformat.py` |
| `ui/settings/setting_dialog.py` | 3.1 KB | 0 | `mainwindow.py`、`theme.py` |
| `ui/settings/setting_interface.py` | 29.3 KB | 0 | `applog.py`、`bgcache.py`、`config.py`、`device.py`、`main.py`、`mainwindow.py`、`restart.py` |
| `ui/syntax_rule_data.py` | 5.2 KB | 38 | `syntax_data.py`、`syntaxruledata.py`、`syntaxrules.py` |
| `ui/syntax_rule_dialog.py` | 40.0 KB | 0 | `syntaxrules.py` |
| `ui/upload_conflict_dialog.py` | 6.9 KB | 8 | `uploaddlg.py` |

## 四、部分（0 个）

| 模块 | 体量 | 数值条数 | 复刻里引用它的文件 | 差什么 |
| --- | --- | --- | --- | --- |

## 五、已读未复刻（1 个）

| 模块 | 体量 | 数值条数 | 关键词 | 文档里在哪提到的 |
| --- | --- | --- | --- | --- |
| `resources/icon/icon_rc.py` | 863.8 KB | 1 | — | `MECHANICS.md` |

## 六、未找到引用（27 个）

| 模块 | 体量 | 关键词 | 备注 |
| --- | --- | --- | --- |
| `core/agent/__init__.py` | 0.3 KB | — | — |
| `core/agent/client.py` | 36.7 KB | — | — |
| `core/agent/core.py` | 23.6 KB | — | — |
| `core/agent/evidence.py` | 10.5 KB | `startup.py` | 复刻 `startup.py` 里出现过这个词，先核对是不是同一块 |
| `core/agent/history.py` | 4.5 KB | — | — |
| `core/agent/program_analysis.py` | 33.3 KB | — | — |
| `core/agent/tool_executor.py` | 12.9 KB | — | — |
| `core/agent/tool_executor_device.py` | 18.2 KB | — | — |
| `core/agent/tool_executor_editor.py` | 38.3 KB | — | — |
| `core/agent/tool_executor_execution.py` | 6.9 KB | — | — |
| `core/agent/tool_executor_program.py` | 38.0 KB | — | — |
| `core/agent/worker.py` | 12.4 KB | — | — |
| `core/agent_runtime.py` | 39.9 KB | `agentprocesswidget.py` | 复刻 `agentprocesswidget.py` 里出现过这个词，先核对是不是同一块 |
| `core/agent_sessions.py` | 31.1 KB | `agentpanel.py` | 复刻 `agentpanel.py` 里出现过这个词，先核对是不是同一块 |
| `ui/agent_host/__init__.py` | 0.3 KB | — | — |
| `ui/agent_host/monitor_comment_worker.py` | 6.4 KB | — | — |
| `ui/components/agent_panel_parts/__init__.py` | 0.2 KB | — | — |
| `ui/components/agent_proposal_widget.py` | 20.2 KB | — | — |
| `ui/main_window_parts/agent_host_tool_router.py` | 13.9 KB | — | — |
| `ui/main_window_parts/agent_host_tools/__init__.py` | 0.2 KB | — | — |
| `ui/main_window_parts/agent_host_tools/common.py` | 0.2 KB | — | — |
| `ui/main_window_parts/agent_host_tools/lifecycle.py` | 18.1 KB | — | — |
| `ui/main_window_parts/agent_host_tools/monitor.py` | 5.1 KB | — | — |
| `ui/main_window_parts/agent_host_tools/project_program.py` | 16.9 KB | — | — |
| `ui/main_window_parts/agent_host_tools/settings.py` | 18.5 KB | `config.py` | 复刻 `config.py` 里出现过这个词，先核对是不是同一块 |
| `ui/main_window_parts/agent_host_tools/ui.py` | 19.3 KB | — | — |
| `ui/main_window_parts/mainwindow_agent.py` | 26.6 KB | — | — |

## 七、这张表不说的
- 不说「已复刻」的那部分就一模一样：标签只证明复刻点了它的名，细节对不对要看 `MECHANICS.md` 里对应的节；有「部分」这一栏就是因为有些模块只做了一半。
- 不说剩下多少小时：体量能比大小，但一个 3 KB 的模块也可能比 50 KB 的难，算法上给不出可靠工期。
- 不数函数个数：原文是 CPython 3.12 的字节码，本机是 3.11，整份 marshal 不能直接读，要数函数得一个模块一个模块过工具，本表没做。
