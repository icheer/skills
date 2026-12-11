---
name: browser-obscura
description: >
  Browser Obscura - 无头浏览器自动化技能。基于 Rust 的 Obscura 引擎,
  支持 fetch 单页抓取(HTML/Text/Markdown/Links/Assets/Cookies/截图/JS 执行)、
  scrape 批量抓取、serve CDP 服务器(Puppeteer/Playwright 可连)、
  mcp 面向 Agent 的浏览器工具集、隐身反指纹模式(--platform、指纹种子、命名身份)、代理、
  会话持久化。
  当任务需要渲染 JS 的页面抓取、页面截图、批量采集、或无头浏览器自动化时使用。
---

# Browser Obscura - 无头浏览器自动化技能

一个轻量级、高性能的无头浏览器自动化工具,基于 Rust 编写的 Obscura 引擎。

> **当前已知最新版本**: Obscura v0.2.9
> **升级**: 运行 `bash scripts/install-obscura.sh` (Linux/macOS) 或 `.\scripts\install-obscura.ps1` (Windows)

## 📋 功能概览

- **网页内容提取**: HTML/Text/Markdown/Links/Assets/Cookies
- **JavaScript 执行**: 在页面上下文中执行自定义脚本
- **页面截图**: PNG 截图和 PDF 导出
- **批量抓取**: 并发处理多个 URL
- **隐身模式**: 反指纹和追踪器拦截
- **CDP 集成**: 支持 Puppeteer/Playwright 连接
- **MCP 服务器**: 面向 Agent 的浏览器自动化工具集
- **中文字体支持**: `serve`/`mcp` 通过 `--font-dir` 加载本地字体

## 🚀 快速开始

### 安装 Obscura

使用自动安装脚本:

```bash
# Linux/macOS
bash scripts/install-obscura.sh

# 安装隐身版（要跑 --stealth 必须用这一种）
OBSCURA_VARIANT=stealth bash scripts/install-obscura.sh

# Windows PowerShell
.\scripts\install-obscura.ps1
```

**发行包变体**(同一平台有四种,包名后缀决定功能集):

| 后缀 | 渲染(截图/PDF) | 隐身 `--stealth` |
|---|---|---|
| 无后缀 | ✅ | ❌ |
| `-stealth` | ✅ | ✅ |
| `-no-render` | ❌ | ❌ |
| `-no-render-stealth` | ❌ | ✅ |

- 用了不含隐身功能的包,`--stealth` 不会生效。`obscura --version` 不区分变体,拿不准时装 `-stealth` 版。
- 另有仅 Linux x86-64 的 `-webgl-preview` 包,见「注意事项和限制 → WebGL」。
- 每个 release 附带 `SHA256SUMS`,可用 `sha256sum -c` 校验下载的包。
- Windows 发行包已内置所需的 Visual C++ 运行库 DLL,无需额外安装 VC++ Redistributable。

### 基础使用

```bash
# 获取页面文本内容
obscura fetch https://example.com --dump text

# 执行 JavaScript 获取标题
obscura fetch https://example.com --eval "document.title"

# 截图
obscura fetch https://example.com --screenshot page.png
```

---

## 📖 详细功能指南

### 1. 网页内容提取 (fetch)

#### 1.1 输出格式

**HTML - 渲染后的 HTML 内容**
```bash
obscura fetch https://news.ycombinator.com --dump html > page.html
```

**Text - 纯文本内容**
```bash
obscura fetch https://en.wikipedia.org/wiki/Rust --dump text
```

**Markdown - 转换为 Markdown 格式**
```bash
obscura fetch https://docs.rs/tokio --dump markdown > docs.md
```

**Links - 提取所有链接**
```bash
obscura fetch https://example.com --dump links
# 输出: 每行一个 URL
```

**Assets - 提取所有资源 URL**
```bash
obscura fetch https://example.com --dump assets
# 输出: NDJSON 格式,包含样式表/脚本/图片/字体等
```

**Cookies - 导出所有 Cookie**
```bash
obscura fetch https://example.com --dump cookies
# 输出: JSON 数组格式
```

**Original - 原始 HTTP 响应**
```bash
# 获取 JavaScript 执行前的原始 HTML
obscura fetch https://my-spa.example --dump original > before.html

# 下载二进制文件 (图片/PDF 等)
obscura fetch https://picsum.photos/200/300 --dump original > photo.jpg
```

#### 1.2 JavaScript 执行

**获取简单值**
```bash
obscura fetch https://example.com --eval "document.title"
obscura fetch https://example.com --eval "window.location.href"
obscura fetch https://example.com --eval "document.querySelectorAll('a').length"
```

**提取结构化数据**
```bash
# 提取 Hacker News 头条
obscura fetch https://news.ycombinator.com --eval "
Array.from(document.querySelectorAll('.titleline > a'))
  .map(a => ({ title: a.textContent, url: a.href }))
"
```

**注意事项:**
- 多语句脚本如果以 `const`/`let` 开头会返回 `null`,需要用 IIFE 包裹:
```bash
obscura fetch https://example.com --eval "
(function(){
  const title = document.title;
  const url = window.location.href;
  return { title, url };
})()
"
```
- 页面脚本中的 `fetch()` 无法设置浏览器禁改的请求头(`Cookie`、`User-Agent`、`Host` 等),此类头会被忽略——需要带这些头请求时用外层 `--user-agent`/`--storage-dir` 等选项控制

#### 1.3 等待策略

**等待事件**
```bash
# 等待 DOM 内容加载
obscura fetch https://example.com --wait-until domcontentloaded

# 等待完全加载 (默认)
obscura fetch https://example.com --wait-until load

# 等待网络空闲 (500ms 内无新请求)
obscura fetch https://example.com --wait-until networkidle2

# 等待网络完全空闲 (500ms 内无任何网络活动)
obscura fetch https://example.com --wait-until networkidle0
```

> **注意**: `networkidle*` 严格遵守 `--timeout` 截止时间——若页面持续有网络活动
> (统计埋点、轮询、WebSocket 等),到时仍未空闲会直接**报错**,而不是静默继续。
> 这类页面改用 `load` + `--selector` / `--wait` 组合。

**等待 CSS 选择器**
```bash
# 等待特定元素出现
obscura fetch https://example.com --selector "#content"

# 组合使用
obscura fetch https://spa.example.com \
  --wait-until networkidle0 \
  --selector ".article-content" \
  --dump markdown
```

**固定延迟**
```bash
# 等待 3 秒后再提取内容
obscura fetch https://example.com --wait 3

# 省略 --wait 则使用自适应等待 (最多 5 秒)
```

**超时控制**
```bash
# 设置 60 秒超时
obscura fetch https://slow-site.example --timeout 60
```

#### 1.4 输出控制

**保存到文件**
```bash
obscura fetch https://example.com --dump markdown -o output.md
obscura fetch https://example.com --dump html > page.html
```

**静默模式 (禁用进度输出)**
```bash
obscura fetch https://example.com --dump text --quiet
```

**与管道结合**
```bash
# 统计单词数
obscura fetch https://example.com --dump text --quiet | wc -w

# 搜索关键词
obscura fetch https://example.com --dump text --quiet | grep "keyword"

# 提取链接并过滤
obscura fetch https://example.com --dump links | grep "\.pdf$"
```

#### 1.5 批量原始抓取 (`fetch --file`)

`--file` 让 fetch 进入批处理模式:每个 URL 以原始 HTTP 响应流式输出(`--dump original` 语义),每个 URL 打印一行 JSON 状态。适合批量下载二进制/非渲染内容;需要渲染后的 DOM 输出请用 `scrape`。

```bash
# 从文件读取 URL(每行一个,# 开头为注释)
obscura fetch --file urls.txt

# 从 stdin 读取
cat urls.txt | obscura fetch --file -

# 并发抓取(默认 1,仅批处理模式生效)
obscura fetch --file urls.txt --concurrency 5
```

---

### 2. 页面截图

**基础截图**
```bash
obscura fetch https://example.com --screenshot page.png
```

**全页截图**
```bash
# 先滚动到底部,再截图
obscura fetch https://example.com \
  --eval "window.scrollTo(0, document.body.scrollHeight)" \
  --screenshot fullpage.png
```

**指定视口大小**
```bash
# 通过 JavaScript 设置视口
obscura fetch https://example.com \
  --eval "/* 设置视口后的截图逻辑 */" \
  --screenshot mobile.png
```

**等待加载后截图**
```bash
obscura fetch https://example.com \
  --wait-until networkidle0 \
  --screenshot page.png
```

---

### 3. 批量抓取 (scrape)

#### 3.1 基础用法

**从命令行传入 URL**
```bash
obscura scrape \
  https://example.com/page1 \
  https://example.com/page2 \
  https://example.com/page3 \
  --eval "document.title"
```

**从文件读取 URL**

`scrape` 只从参数接收 URL,**不读 stdin**——`scrape -` 会把 `-` 当成相对 URL 报 `Invalid URL`。把文件内容展开成参数:

```bash
# urls.txt 每行一个 URL
xargs obscura scrape --eval "document.title" < urls.txt

# 等价写法
obscura scrape $(cat urls.txt) --eval "document.title"
```

> `--concurrency` 默认 10,URL 很多时注意对目标站点的压力。

#### 3.2 并发控制

```bash
# 默认并发数为 10
obscura scrape url1 url2 url3 --eval "document.title"

# 设置并发数为 25
obscura scrape url1 url2 url3 --concurrency 25 --eval "document.title"

# 低并发 (避免被限流)
obscura scrape url1 url2 url3 --concurrency 2 --eval "document.title"
```

#### 3.3 输出格式

**JSON 格式 (默认)**
```bash
obscura scrape url1 url2 url3 \
  --eval "({ title: document.title, url: location.href })" \
  --format json
```

**纯文本格式**
```bash
obscura scrape url1 url2 url3 \
  --eval "document.title" \
  --format text
```

#### 3.4 超时设置

```bash
# 每个 URL 的超时时间 (默认 60 秒)
obscura scrape url1 url2 url3 \
  --timeout 120 \
  --eval "document.title"
```

#### 3.5 实际应用示例

**批量提取文章元数据**
```bash
obscura scrape \
  https://blog.example.com/post-1 \
  https://blog.example.com/post-2 \
  https://blog.example.com/post-3 \
  --concurrency 10 \
  --eval "({
    title: document.querySelector('h1').textContent,
    author: document.querySelector('.author')?.textContent,
    date: document.querySelector('.date')?.textContent,
    excerpt: document.querySelector('.excerpt')?.textContent
  })" \
  --format json > articles.json
```

**监控页面变化**
```bash
# 定期检查多个页面的标题
while true; do
  obscura scrape url1 url2 url3 \
    --eval "document.title" \
    --quiet \
    --format json > snapshot.json
  sleep 300  # 每 5 分钟检查一次
done
```

---

### 4. 代理配置

#### 4.1 HTTP 代理

```bash
obscura --proxy http://user:pass@proxy.example.com:8080 \
  fetch https://example.com --dump text
```

#### 4.2 SOCKS5 代理

```bash
obscura --proxy socks5://user:pass@proxy.example.com:1080 \
  fetch https://example.com --dump text
```

#### 4.3 代理与批量抓取

```bash
# 通过代理批量抓取
obscura --proxy socks5://user:pass@proxy.example.com:1080 \
  scrape url1 url2 url3 \
  --concurrency 10 \
  --eval "document.title"
```

#### 4.4 代理失败不会回退直连

`--proxy` 配置无效(格式错误、无法解析)时命令**直接报错退出**,不会悄悄改用本机 IP 直连。排查时先确认代理 URL 格式和连通性。日志里代理凭据会被打码。

---

### 5. Cookie 和存储管理

#### 5.1 持久化存储

```bash
# 指定存储目录，保存 cookies 和 localStorage
obscura --storage-dir ./browser-data \
  fetch https://example.com/login --dump text

# 后续请求会自动使用之前保存的 cookies
obscura --storage-dir ./browser-data \
  fetch https://example.com/dashboard --dump text
```

> **serve 模式下的连接隔离**: 多个 CDP 客户端连接同一个 `--storage-dir` 的 serve 实例时,
> 每个连接获得独立的 localStorage 写时复制快照和全新的 IndexedDB,互不污染;
> 连接关闭后,变更过的 localStorage 键会合并回持久 profile。

**`--storage-dir` 的生效范围:**

| 子命令 | 是否生效 |
|---|---|
| `fetch` | ✅ |
| `serve`(单 worker,默认) | ✅ |
| `serve --workers N`(N > 1) | ❌ 不转发给 worker,登录态丢失 |
| `scrape` | ❌ 不转发 |
| `mcp` | ✅ 但需写在 `mcp` 之前,或用环境变量 `OBSCURA_STORAGE_DIR` |

需要登录态的批量任务:用 `serve`(不加 `--workers`)挂着同一 `--storage-dir`,由 Puppeteer/Playwright 并发驱动多个页面;或改用多个 `fetch`。

```bash
# MCP: 存储目录放在子命令之前
obscura --storage-dir ./session mcp
```

其他要点:
- 只持久化 cookies 和 `localStorage`。**IndexedDB 和 `sessionStorage` 不落盘**,重启后丢失。
- Cookie 罐上限:每个域名 180 条、总计 3,300 条,超出淘汰最旧的。
- 保存失败(目录无法创建等)只打一条 error 日志;`--quiet` 会把它吞掉。依赖登录态时别加 `--quiet`,或事后确认 `cookies.json` 存在:
  ```bash
  ls ./session/cookies.json
  ```
- `cookies.json` 是明文的登录凭据,整个目录按凭据仓库对待:不进版本控制、不进共享备份。

#### 5.2 导出 Cookies

```bash
# 导出所有 cookies (包括 HttpOnly)
obscura fetch https://example.com --dump cookies > cookies.json
```

#### 5.3 会话保持示例

```bash
# 1. 登录并保存会话
obscura --storage-dir ./session \
  fetch https://example.com/login --wait 5

# 2. 使用保存的会话访问其他页面
obscura --storage-dir ./session \
  fetch https://example.com/profile --dump text
```

---

### 6. 隐身模式

#### 6.1 启用隐身模式

隐身模式提供：
- 一致的浏览器指纹 (TLS/HTTP/User-Agent)
- 随机化指纹 (GPU/屏幕/Canvas/音频/电池)
- 真实的 `navigator.userAgentData`
- 屏蔽 `navigator.webdriver`
- 追踪器域名拦截 (3,520+ 域名)

> 仅 `-stealth` 发行包支持。标准包上该参数不会生效,见「安装 Obscura」。

```bash
# 启用隐身模式
obscura --stealth fetch https://example.com --dump text

# 隐身模式 + 代理
obscura --stealth --proxy socks5://user:pass@proxy.example.com:1080 \
  fetch https://example.com --dump text

# 隐身模式 + 截图
obscura --stealth fetch https://example.com --screenshot page.png
```

**隐身模式挡不住的情况**(遇到就换思路,不要原地重试):

| 能应对 | 不能应对 |
|---|---|
| 检查 TLS 指纹 / User-Agent 的基础检测 | Cloudflare 交互式挑战 |
| 依赖第三方统计脚本可达的站点 | DataDome、Akamai 主动挑战 |
| | 验证码 |
| | 基于 IP 的限流(换代理) |
| | TCP/IP 被动指纹(见下) |

TCP/IP 被动指纹由内核决定,Obscura 改不了:同一个二进制在 Linux 和 macOS 上发出的 SYN 包不一样。在意这一点,就把 Obscura 跑在目标系统的主机/VM 上,或经由目标系统的代理出口。

#### 6.2 隐身模式最佳实践

```bash
# 完整的反检测配置
obscura --stealth \
  --proxy socks5://user:pass@proxy.example.com:1080 \
  --user-agent "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36" \
  --storage-dir ./session \
  fetch https://example.com --dump text
```

> **注意**: 显式指定的 `--user-agent` 会**覆盖**隐身模式的 UA,
> 同时作用于请求头、client hints 和 `navigator.userAgent`。不指定则使用隐身模式自带的指纹。

**时区和地理位置要与代理出口对齐。** 时区默认是 `Europe/Berlin`,用其他地区的代理时不改就会自相矛盾:

```bash
OBSCURA_TIMEZONE=America/New_York OBSCURA_GEOLOCATION="40.7128,-74.0060" \
  obscura --stealth --proxy socks5://us-proxy:1080 \
  fetch https://example.com --dump text
```

#### 6.3 选择伪装的操作系统 (`--platform`)

隐身身份默认声称是 Windows。`--platform` 让 UA、client hints、HTTP/2 指纹和 `navigator` 一起切换到指定系统:

```bash
obscura --stealth --platform macos fetch https://example.com --dump text
obscura --stealth --platform linux  fetch https://example.com --dump text
obscura --stealth --platform host   fetch https://example.com --dump text   # 跟随本机系统
```

#### 6.4 持久指纹 (`--fingerprint-seed`)

屏幕尺寸、CPU 核数、设备内存、模拟音频等值默认每次启动随机。想让同一"身份"跨导航、跨 worker、跨重启保持一致,给它固定一个种子(0 ~ 4294967295 的整数):

```bash
OBSCURA_FINGERPRINT_SEED=3742901571 obscura --stealth serve --port 9222
```

- 种子**不固定** UA、TLS 指纹、IP 和原生渲染器,复现时要保持相同的构建版本和其他设置。
- 想分开的身份用不同的种子和进程;复用同一种子反而让站点能把会话关联起来。

#### 6.5 命名身份 (`obscura identity`)

把代理、时区、地理位置、`--platform`、指纹种子、隐身开关和存储目录打包成一个命名身份,之后一条 `--identity` 就能复现整套配置,不用每次拼一长串参数。

```bash
# 创建身份（所有选项都可省略）
obscura identity add alice \
  --proxy 'http://user:${ALICE_PROXY_PASS}@proxy.example.com:8080' \
  --timezone America/New_York \
  --geolocation 40.71,-74.00 \
  --platform macos \
  --fingerprint-seed 3742901571 \
  --stealth

# 管理命令
obscura identity list              # 列出所有身份
obscura identity show alice        # 查看设置（代理密码打码）
obscura identity add alice --force ...   # 覆盖设置，保留 cookies
obscura identity remove alice      # 删除设置和默认存储目录
obscura identity profiles          # 列出可用的内置浏览器 profile
```

```bash
# 使用：--identity 是全局参数，放在子命令前后都行
obscura --identity alice fetch https://example.com --dump text
obscura serve --port 9222 --identity alice
obscura --identity alice scrape url1 url2 --eval "document.title"
obscura --identity alice mcp
```

**要点:**
- **优先级**: 显式参数(`--proxy`、`--user-agent`、`--storage-dir`、`--platform`) > 身份里保存的值 > 环境变量(`OBSCURA_PROFILE`、`OBSCURA_TIMEZONE`、`OBSCURA_GEOLOCATION`、`OBSCURA_FINGERPRINT_SEED`)。命令行或身份里任一处带 `--stealth` 即开启隐身。
- **代理密码用 `${VAR}` 引用**而不是写明文: 单引号包住 URL 防止 shell 展开,Obscura 每次加载身份时才读取该变量,变量未设置或为空则直接报错。
- 身份自带存储目录(默认 `~/.config/obscura/identities/<name>/storage`,Windows 为 `%APPDATA%\obscura\identities`),cookies 和 localStorage 持久化其中。`fetch`、单 worker `serve`、`mcp` 可用;`scrape` 和多 worker `serve` 不继承存储目录,其余设置照常继承。
- 一个身份配一个粘性代理会话,时区/地理位置设成代理所在地区。同一个 IP 在多个身份间切换本身就是可疑信号。

---

### 7. 中文字体支持 (`--font-dir`)

> 仅限 `render` 构建版本(即带截图功能的版本)

Obscura 内置字体集不含中文,截图时汉字会显示为方块。`--font-dir` 让你指向系统或自定义字体目录,引擎会在每个 worker 启动时递归扫描并加载其中所有字体文件(`.ttf`、`.otf`、`.woff2` 等)。

此参数在 `serve` 和 `mcp` 子命令上可用,可重复指定多个目录。

#### 7.1 快速解决截图乱码

**Windows（直接用系统字体）**

```powershell
obscura serve --font-dir "C:\Windows\Fonts" --port 9222
```

**Linux（Noto 中文字体）**

```bash
# 先安装字体（如未安装）
sudo apt install fonts-noto-cjk

# 启动时加载
obscura serve --font-dir /usr/share/fonts --port 9222
```

**macOS**

```bash
obscura serve --font-dir /Library/Fonts --font-dir ~/Library/Fonts --port 9222
```

#### 7.2 加载自定义字体包

```bash
# 将字体集中放到一个目录，保持主字体目录干净
mkdir -p ~/obscura-fonts
cp /path/to/NotoSansCJK*.ttf ~/obscura-fonts/

obscura serve --font-dir ~/obscura-fonts --port 9222
```

#### 7.3 多目录叠加（可重复）

```bash
# 系统字体 + 项目私有字体
obscura serve \
  --font-dir /usr/share/fonts \
  --font-dir ./project-fonts \
  --stealth \
  --port 9222
```

#### 7.4 结合截图验证字体是否生效

```bash
# 先启动带字体的 serve
obscura serve --font-dir /usr/share/fonts/noto &

# 用 Puppeteer 截一张含中文内容的页面，或直接 fetch --screenshot
obscura fetch "https://zh.wikipedia.org/wiki/汉字" \
  --wait-until networkidle0 \
  --screenshot /tmp/cn-test.png
```

> **注意**: `obscura fetch` 无法直接使用 `--font-dir`——该参数仅对 `obscura serve` 和 `obscura mcp` 生效。直接运行 `obscura fetch --screenshot` 暂不支持加载自定义字体。

---

### 8. CDP 服务器模式

#### 8.1 启动 CDP 服务器

```bash
# 默认端口 9222
obscura serve

# 指定端口
obscura serve --port 9333

# 启用隐身模式
obscura serve --stealth --port 9222

# 多工作进程
obscura serve --workers 4 --port 9222

# 中文字体支持（需要 render 构建版本）
obscura serve --font-dir /usr/share/fonts/noto --port 9222

# 完整配置：多工作进程 + 隐身 + 中文字体
obscura serve --workers 4 --stealth --font-dir /usr/share/fonts --port 9222
```

#### 8.2 连接数限制与 Worker 回收

长时运行/多客户端场景下,用这些参数控制资源占用:

```bash
# 限制每个 worker 的最大 CDP 连接数（默认 128，超出返回 503 而非排队）
# 多 worker 时该限额按 worker 计,服务端总上限 = workers × max-connections
obscura serve --max-connections 64 --port 9222

# Worker 回收（均需 --workers > 1，防止内存/状态累积）:
obscura serve --workers 4 \
  --worker-max-connections 500 \   # 服务 N 个连接后回收换新
  --worker-max-rss 2048 \          # 常驻内存超 2048MB 回收（仅 Linux，每 2s 采样）
  --worker-max-age 3600 \          # 运行满 3600s 回收
  --worker-drain-timeout 60 \      # 被替换的 worker 最多再服务 60s（默认 120）
  --port 9222
```

#### 8.3 其他 serve 选项

```bash
# 静默日志（页面大量 console 告警时降噪）
obscura serve --quiet --port 9222

# 就绪文件：V8 初始化完成、端口绑定后原子写入地址，供脚本/systemd 等待（仅 --workers 1）
obscura serve --ready-file /tmp/obscura.ready --port 9222

# 允许访问 file:// URL（默认在网络加载层统一拦截——包括页面脚本发起的请求和子资源，防读取本地文件；仅可信网络下开启）
obscura serve --allow-file-access --port 9222
```

> `--ready-file` 与 `--workers N`(N > 1)不能同时使用,否则启动即报 `--ready-file requires --workers 1`。多 worker 时改为轮询 `http://127.0.0.1:<port>/json/version` 判断就绪。
#### 8.4 与 Puppeteer 集成

```javascript
import puppeteer from 'puppeteer-core';

const browser = await puppeteer.connect({
  browserWSEndpoint: 'ws://127.0.0.1:9222/devtools/browser',
});

const page = await browser.newPage();
await page.goto('https://news.ycombinator.com');

const stories = await page.evaluate(() =>
  Array.from(document.querySelectorAll('.titleline > a'))
    .map(a => ({ title: a.textContent, url: a.href }))
);

console.log(stories);
await browser.close();
```

#### 8.5 与 Playwright 集成

```javascript
import { chromium } from 'playwright-core';

const browser = await chromium.connectOverCDP({
  endpointURL: 'ws://127.0.0.1:9222',
});

const context = await browser.contexts()[0];
const page = await context.newPage();

await page.goto('https://en.wikipedia.org/wiki/Web_scraping');
await page.screenshot({ path: 'wikipedia.png', fullPage: true });

await browser.close();
```

#### 8.6 请求拦截 (Mock 导航请求)

主文档请求可在传输前被拦截并由客户端直接响应,适合离线测试、mock 服务端数据或复现难以构造的服务端状态。

**Playwright**
```javascript
import { chromium } from 'playwright-core';

const browser = await chromium.connectOverCDP({ endpointURL: 'ws://127.0.0.1:9222' });
const page = await browser.contexts()[0].newPage();

await page.route('**/api/data', route =>
  route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify({ mock: true }),
  })
);

await page.goto('https://app.example.com');
await browser.close();
```

**Puppeteer**
```javascript
import puppeteer from 'puppeteer-core';

const browser = await puppeteer.connect({
  browserWSEndpoint: 'ws://127.0.0.1:9222/devtools/browser',
});
const page = await browser.newPage();
await page.setRequestInterception(true);

page.on('request', req => {
  if (req.isNavigationRequest()) {
    req.respond({ status: 200, contentType: 'text/html', body: '<h1>Mocked</h1>' });
  } else {
    req.continue();
  }
});

await page.goto('https://example.com');
await browser.close();
```

> 拦截响应会保留二进制 body 和重复的 `Set-Cookie` 头;`abort()`、重定向等也按预期工作。

---

### 9. MCP 服务器模式 (`obscura mcp`)

面向 Agent/LLM 的浏览器自动化工具集,暴露 `browser_snapshot`、`browser_evaluate`、`browser_click`、`browser_type`、`browser_fill_form`、`browser_wait_for`、`browser_wait_for_function`、`browser_navigate`、`browser_tabs`、`browser_take_screenshot` 等工具;另有 `web_search` 联网搜索工具,需显式启用(见下文)。

```bash
# stdio 模式（供 MCP 客户端以子进程方式拉起）
obscura mcp

# HTTP 模式（默认 127.0.0.1:3000）
obscura mcp --http --port 3000

# 常用组合：隐身 + 代理 + 中文字体
obscura mcp --http --stealth --proxy socks5://proxy:1080 \
  --font-dir /usr/share/fonts --port 3000
```

#### 9.1 启用 web_search(可选)

默认关闭。设置环境变量后,MCP 工具集会多出 `web_search`——用 Keenable 搜索网页,再用 `browser_navigate` 打开结果,形成"搜索 → 打开 → 提取"的闭环:

```bash
# 启用(注意: 启用后搜索查询会发送给 Keenable 外部服务)
OBSCURA_WEB_SEARCH=keenable obscura mcp --http --port 3000

# 可选: 配置 API key(不配则用公共端点)
KEENABLE_API_KEY=your-key OBSCURA_WEB_SEARCH=keenable obscura mcp
```

**工具行为要点:**
- `browser_snapshot`: 返回可操作引用(accessible name、控件状态、可见文本),后续动作用引用定位;过期引用会在动作前被拒绝
- `browser_evaluate`: 脚本执行一次、自动 await 返回的 Promise;失败时返回 `isError: true` 而非报错中断;多次调用之间顶层 `const`/`let` 声明保留可访问,可在前一步声明辅助函数供后续复用
- `browser_wait_for_function`: 谓词式等待——轮询执行一段 JS 直到返回真值或超时,比固定 `--wait` 更适合等异步渲染完成;等待期间页面任务照常驱动,依赖网络回调的谓词也能完成
- `browser_fill_form`: 某字段填写失败时在提交前停止,不会带着残缺数据提交
- 标签页切换保留运行时状态(全局变量、事件监听、pending Promise)
- 对话框为非交互模式: `alert()` 不阻塞、`confirm()` 返回 `false`、`prompt()` 返回 `null`——点击会触发 `confirm` 的控件(如"确认删除")时页面会走**取消**分支。需要自动接受时,先 `browser_evaluate` 覆盖 `window.confirm = () => true` 再点击

---

### 10. 服务认证（CDP/MCP Token）

CDP/MCP 服务对**非回环地址**绑定强制要求 Bearer Token(至少32字节)。

```bash
# 生成 token
TOKEN=$(openssl rand -hex 32)

# 启动带认证的 CDP 服务
OBSCURA_CDP_TOKEN="$TOKEN" obscura serve --host 0.0.0.0 --port 9222

# Puppeteer 连接时传入 token
# extraHTTPHeaders: { Authorization: `Bearer ${TOKEN}` }
```

```bash
# MCP 服务认证
OBSCURA_MCP_TOKEN="$TOKEN" obscura mcp --http --host 0.0.0.0 --port 3000
```

带 `Origin` 头的 WebSocket 连接(如网页端 CDP 客户端)默认只接受端点自身的 Origin,其他 Origin 需显式放行:

```bash
OBSCURA_CDP_ALLOWED_ORIGINS="https://my-ide.example" \
  obscura serve --host 0.0.0.0 --port 9222
```

> 不带 Origin 的原生客户端(Puppeteer/Playwright 等)不受此限制,Host 校验和 Bearer 认证始终生效。

---

### 11. 高级选项

#### 11.1 自定义 User-Agent

```bash
obscura --user-agent "Mozilla/5.0 (iPhone; CPU iPhone OS 14_0 like Mac OS X)" \
  fetch https://example.com --dump text
```

#### 11.2 遵守 robots.txt

```bash
# 默认不遵守，启用此选项会检查 robots.txt
obscura --obey-robots fetch https://example.com --dump text
```

#### 11.3 允许本地网络访问

```bash
# 默认阻止 localhost/RFC1918/链路本地请求
# 开发测试时可启用
obscura --allow-private-network fetch http://localhost:3000 --dump text
```

#### 11.4 V8 引擎参数

```bash
# 调整 V8 堆大小
obscura --v8-flags "--max-old-space-size=4096" \
  fetch https://example.com --dump text
```

#### 11.5 环境变量

```bash
# 脚本执行超时 (毫秒)
export OBSCURA_SCRIPT_DEADLINE_MS=60000

# 响应体缓存限制 (字节)
export OBSCURA_NETWORK_BODY_BUFFER_BYTES=4194304

obscura fetch https://example.com --dump text
```

```bash
# 持久存储目录（mcp 只能通过这个变量或 mcp 之前的 --storage-dir 指定）
export OBSCURA_STORAGE_DIR=./session

# 时区（默认 Europe/Berlin）与 navigator.geolocation 坐标
export OBSCURA_TIMEZONE=America/New_York
export OBSCURA_GEOLOCATION="40.7128,-74.0060"

# 持久指纹种子（0 ~ 4294967295）
export OBSCURA_FINGERPRINT_SEED=3742901571

# 固定 / 轮换内置浏览器 profile
export OBSCURA_PROFILE=2             # 按序号固定一个 profile
export OBSCURA_ROTATE_PROFILE=1      # 每个浏览器上下文随机；用持久指纹种子时建议关闭轮换或固定 profile

# MCP 联网搜索：OBSCURA_WEB_SEARCH=keenable（见“MCP 服务器模式”）
```

完整列表见官方 [Environment variables](https://github.com/h4ckf0r0day/obscura/blob/main/docs/Environment-variables.md)。

---

## 🎯 实际应用场景

### 场景 1: 新闻监控

```bash
#!/bin/bash
# monitor-news.sh - 监控新闻网站更新

URLS=(
  "https://news.ycombinator.com"
  "https://reddit.com/r/programming"
  "https://dev.to"
)

while true; do
  timestamp=$(date +%Y%m%d_%H%M%S)
  
  obscura scrape "${URLS[@]}" \
    --concurrency 3 \
    --eval "({
      url: location.href,
      title: document.title,
      headlines: Array.from(document.querySelectorAll('h1, h2, h3'))
        .slice(0, 10)
        .map(h => h.textContent.trim())
    })" \
    --format json > "snapshot_${timestamp}.json"
  
  echo "[$(date)] Snapshot saved"
  sleep 600  # 每 10 分钟检查一次
done
```

### 场景 2: 网页归档

```bash
#!/bin/bash
# archive-page.sh - 完整归档网页

URL="$1"
OUTPUT_DIR="archive_$(date +%Y%m%d_%H%M%S)"

mkdir -p "$OUTPUT_DIR"

echo "归档: $URL"

# 1. 保存 HTML
obscura fetch "$URL" --dump html > "$OUTPUT_DIR/page.html"

# 2. 保存 Markdown
obscura fetch "$URL" --dump markdown > "$OUTPUT_DIR/page.md"

# 3. 保存截图
obscura fetch "$URL" --screenshot "$OUTPUT_DIR/screenshot.png"

# 4. 保存所有链接
obscura fetch "$URL" --dump links > "$OUTPUT_DIR/links.txt"

# 5. 保存资源列表
obscura fetch "$URL" --dump assets > "$OUTPUT_DIR/assets.ndjson"

# 6. 保存 cookies
obscura fetch "$URL" --dump cookies > "$OUTPUT_DIR/cookies.json"

echo "归档完成: $OUTPUT_DIR"
```

### 场景 3: 数据采集管道

```bash
#!/bin/bash
# scrape-pipeline.sh - 批量数据采集

# 1. 获取列表页的所有文章链接
obscura fetch https://blog.example.com \
  --dump links \
  --quiet | grep "/post/" > article_urls.txt

# 2. 批量抓取文章内容
obscura scrape $(cat article_urls.txt) \
  --concurrency 20 \
  --eval "({
    url: location.href,
    title: document.querySelector('h1')?.textContent,
    author: document.querySelector('.author')?.textContent,
    date: document.querySelector('.date')?.textContent,
    content: document.querySelector('article')?.textContent,
    tags: Array.from(document.querySelectorAll('.tag')).map(t => t.textContent)
  })" \
  --format json > articles.json

# 3. 处理数据
jq '.[] | {title, author, date}' articles.json > metadata.json

echo "采集完成，共 $(wc -l < article_urls.txt) 篇文章"
```

### 场景 4: API 端点发现

```bash
#!/bin/bash
# discover-apis.sh - 发现页面中的 API 端点

URL="$1"

echo "分析: $URL"

# 提取所有外部资源
obscura fetch "$URL" --dump assets | \
  jq -r 'select(.url | test("api|graphql|rest")) | .url' | \
  sort -u > api_endpoints.txt

echo "发现 $(wc -l < api_endpoints.txt) 个可能的 API 端点"
cat api_endpoints.txt
```

### 场景 5: 隐身爬虫

```bash
#!/bin/bash
# stealth-scraper.sh - 使用隐身模式和代理的爬虫

PROXY="socks5://user:pass@proxy.example.com:1080"
STORAGE_DIR="./stealth-session"

# 创建会话目录
mkdir -p "$STORAGE_DIR"

# 第一次访问，建立会话
obscura --stealth \
  --proxy "$PROXY" \
  --storage-dir "$STORAGE_DIR" \
  --user-agent "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36" \
  fetch https://example.com --wait 3

# 后续请求使用相同会话
for page in page1 page2 page3; do
  obscura --stealth \
    --proxy "$PROXY" \
    --storage-dir "$STORAGE_DIR" \
    fetch "https://example.com/$page" \
    --dump markdown > "${page}.md"
  
  sleep $(( RANDOM % 5 + 2 ))  # 随机延迟 2-7 秒
done
```

---

## ⚠️ 注意事项和限制

### 1. 与 Chrome 的差异

Obscura **不是** Chrome 的完整实现，某些功能有差异：
- ❌ Service Workers
- ❌ 原生媒体解码
- ❌ GPU 效果
- ❌ PDF 结构化输出
- ⚠️ WebGL:标准包里 `canvas.getContext('webgl')` 返回 `null`(见下)
- ⚠️ 长尾 CSS 特性
- ⚠️ 部分 Web APIs
- ⚠️ 系统字体光栅化

**WebGL 预览版(仅 Linux x86-64,可选)**

依赖 WebGL 的图表/3D 页面在标准包里画不出来。需要时改用单独的 `obscura-x86_64-linux-webgl-preview.tar.gz`(内含图形 helper 和运行库,该包的 CLI 同样支持 `--stealth`),并显式开启:

```bash
# 前置：安装 bubblewrap，且允许非特权用户命名空间
OBSCURA_WEBGL_ENABLE=1 \
OBSCURA_WEBGL_HELPER="$PWD/obscura-webgl-helper" \
OBSCURA_WEBGL_RUNTIME_DIR="$PWD/runtime" \
./obscura fetch 'data:text/html,<canvas></canvas>' \
  --eval "document.querySelector('canvas').getContext('webgl') !== null"
# 最后一行输出 true 即可用；false 说明 bwrap 缺失、沙箱或图形初始化失败
```

这是预览级子集,不是完整 WebGL:仅 WebGL 1(无 WebGL 2、视频/立方体贴图、OffscreenCanvas、上下文恢复),每个文档最多 4 个上下文,每个 helper 累计 5 秒 CPU 预算。页面不请求 WebGL 就不会启动 helper。

### 2. 多语句 JavaScript 陷阱

```bash
# ❌ 错误：返回 null
obscura fetch https://example.com --eval "const title = document.title; title"

# ✅ 正确：使用 IIFE
obscura fetch https://example.com --eval "(function(){ const title = document.title; return title; })()"

# ✅ 或者：使用简单表达式
obscura fetch https://example.com --eval "document.title"
```

### 3. SSRF 防护

默认情况下，Obscura 阻止以下请求：
- `localhost` / `127.0.0.1`
- RFC1918 私有地址 (10.x, 172.16-31.x, 192.168.x)
- 链路本地地址

开发测试时使用 `--allow-private-network` 绕过。

### 4. scrape 命令依赖

`scrape` 命令需要 `obscura-worker` 二进制文件在同一目录或 PATH 中。

### 5. 渲染功能

截图和 PDF 功能需要使用带 `render` 特性编译的版本。官方发布的二进制文件已包含此特性。

### 6. HTTP 错误响应

空响应体的 HTTP 错误响应(4xx/5xx)会使导航**失败并报错**,而不是返回一个"成功"的空页面。抓取报错时先确认目标 URL 本身是否返回了错误状态码。

---

## 🔧 故障排查

### 问题: 命令未找到

```bash
# 检查安装
which obscura

# 添加到 PATH (Linux/macOS)
export PATH="$HOME/.local/bin:$PATH"

# 添加到 PATH (Windows PowerShell)
$env:Path += ";$HOME\.local\bin"
```

### 问题: GLIBC 版本错误 (Linux)

```
error while loading shared libraries: libc.so.6: version 'GLIBC_2.35' not found
```

**解决方案:**
1. 升级到 Ubuntu 22.04+ 或等效版本
2. 或使用 Docker: `docker run h4ckf0r0day/obscura`
3. 或从源码编译

### 问题: macOS Gatekeeper 警告

```bash
# 移除隔离标记
xattr -d com.apple.quarantine ./obscura
```

### 问题: 截图为空白

**可能原因:**
1. 页面加载未完成 - 使用 `--wait-until networkidle0`
2. JavaScript 渲染需要时间 - 添加 `--wait 3`
3. 需要滚动 - 使用 `--eval` 滚动到目标位置

```bash
# 解决方案
obscura fetch https://example.com \
  --wait-until networkidle0 \
  --wait 2 \
  --screenshot page.png
```

### 问题: 超时错误

```bash
# 增加超时时间
obscura fetch https://slow-site.example --timeout 120

# 或调整脚本超时
export OBSCURA_SCRIPT_DEADLINE_MS=60000
```

### 问题: networkidle 一直等不到

部分页面持续有网络活动(统计埋点、轮询、WebSocket),`--wait-until networkidle0/2` 永远等不到空闲,到 `--timeout` 截止会直接报错而不是静默继续:

```bash
# 方案 1: 页面确实需要很久才安静,放宽超时
obscura fetch https://example.com --wait-until networkidle0 --timeout 120

# 方案 2: 不依赖网络空闲,改用 load + 元素/固定等待
obscura fetch https://example.com \
  --wait-until load \
  --selector "#main-content" \
  --wait 2
```

---

## 📚 更多资源

- **官方仓库**: https://github.com/h4ckf0r0day/obscura
- **文档**: https://github.com/h4ckf0r0day/obscura/tree/main/docs
- **问题反馈**: https://github.com/h4ckf0r0day/obscura/issues

---

## 📝 最佳实践

### 1. 选择合适的等待策略

```bash
# 静态页面：快速加载
obscura fetch https://example.com --wait-until domcontentloaded

# 普通页面：平衡速度和完整性
obscura fetch https://example.com --wait-until load

# SPA 应用：等待异步内容
obscura fetch https://spa.example.com --wait-until networkidle0

# 复杂交互：组合使用
obscura fetch https://complex.example.com \
  --wait-until networkidle0 \
  --selector "#main-content" \
  --wait 2
```

### 2. 错误处理和重试

```bash
#!/bin/bash
# 带重试的 fetch

URL="$1"
MAX_RETRIES=3
RETRY_DELAY=5

for i in $(seq 1 $MAX_RETRIES); do
  if obscura fetch "$URL" --dump text --quiet > output.txt 2>/dev/null; then
    echo "成功"
    exit 0
  else
    echo "尝试 $i/$MAX_RETRIES 失败"
    [ $i -lt $MAX_RETRIES ] && sleep $RETRY_DELAY
  fi
done

echo "所有重试均失败"
exit 1
```

### 3. 速率限制

```bash
#!/bin/bash
# 限制请求速率，避免被封

URLS=(url1 url2 url3)
DELAY=2

for url in "${URLS[@]}"; do
  obscura fetch "$url" --dump text > "$(basename "$url").txt"
  sleep $DELAY
done
```

### 4. 数据验证

```bash
#!/bin/bash
# 验证抓取结果

URL="$1"
OUTPUT="page.html"

obscura fetch "$URL" --dump html > "$OUTPUT"

# 检查文件大小
if [ ! -s "$OUTPUT" ]; then
  echo "错误：输出为空"
  exit 1
fi

# 检查是否包含预期内容
if ! grep -q "<title>" "$OUTPUT"; then
  echo "警告：未找到 title 标签"
fi

echo "验证通过"
```

### 5. 资源清理

```bash
#!/bin/bash
# 自动清理临时文件

TEMP_DIR=$(mktemp -d)
trap "rm -rf $TEMP_DIR" EXIT

obscura fetch https://example.com \
  --dump html > "$TEMP_DIR/page.html"

# 处理数据
grep "keyword" "$TEMP_DIR/page.html"

# 脚本结束时自动清理
```

---

## 🎓 从入门到精通

### 新手路径

1. **第一步**: 基础内容提取
   ```bash
   obscura fetch https://example.com --dump text
   ```

2. **第二步**: 使用不同格式
   ```bash
   obscura fetch https://example.com --dump markdown
   obscura fetch https://example.com --dump links
   ```

3. **第三步**: 执行 JavaScript
   ```bash
   obscura fetch https://example.com --eval "document.title"
   ```

4. **第四步**: 等待策略
   ```bash
   obscura fetch https://example.com --wait-until networkidle0
   ```

### 进阶路径

1. **批量操作**
   ```bash
   obscura scrape url1 url2 url3 --eval "document.title"
   ```

2. **截图功能**
   ```bash
   obscura fetch https://example.com --screenshot page.png
   ```

3. **会话管理**
   ```bash
   obscura --storage-dir ./session fetch https://example.com
   ```

### 专家路径

1. **隐身模式 + 代理**
   ```bash
   obscura --stealth --proxy socks5://proxy fetch https://example.com
   ```

2. **CDP 自动化**
   ```bash
   obscura serve --stealth --port 9222
   # 然后使用 Puppeteer/Playwright 连接
   ```

3. **生产环境部署**
   ```bash
   obscura serve --workers 8 --port 9222
   ```

---

## 💡 提示和技巧

1. **快速测试**: 使用 `--quiet` 减少输出噪音
2. **调试**: 移除 `--quiet` 查看详细日志
3. **性能优化**: 根据需求选择最小的 `--wait-until` 级别
4. **避免检测**: 结合 `--stealth`、代理和随机延迟
5. **数据管道**: 利用 Unix 管道和 `jq` 处理 JSON 输出
6. **批量作业**: 使用 `xargs` 或 `parallel` 并行处理多个 URL

---

**许可证**: Apache 2.0 (遵循 Obscura 项目)