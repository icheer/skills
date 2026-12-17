# Edge TTS 音色列表与播客场景推荐

> 💡 **使用建议**：根据播客主题选择合适的音色组合，避免音色风格与内容严重不匹配。

---

## 逐句风格速查

以 [voice_styles.json](voice_styles.json) 中的完整基础音色 ID 为准。表中 58 个音色同步自 [WebUI 音色目录 bf5d224](https://github.com/icheer/edgetts-cloudflare-workers-webui/blob/bf5d22451a45541adb62ca8ddd8d6c239db02044/src/voices.js)，其中 26 个列出了额外风格。空数组或未收录的音色只用自然语气（无后缀）。同名方言音色要单独查表。

| 角色 | 可选风格举例 | 使用提示 |
|---|---|---|
| 晓晓 | `cheerful`、`excited`、`gentle`、`whispering` | 轻松开场、惊喜、安慰、耳语 |
| 云希（普通话） | `chat`、`cheerful`、`embarrassed`、`depressed` | 闲聊、自嘲或失落。兴奋时可按语境选愉快，避免使用不支持的 `excited` |
| 晓涵 | `calm`、`serious`、`gentle` | 平静解释、严肃提醒、温和回应 |
| 云扬 | `customerservice`、`narration-professional`、`newscast-casual` | 对话以自然语气为主，专业旁白可用 `narration-professional` |

同一角色始终保留基础 ID，例如 `zh-CN-XiaoxiaoNeural`、`zh-CN-XiaoxiaoNeural__cheerful`、`zh-CN-XiaoxiaoNeural__cheerful__0.9`。仅有风格时强度为 1。

## 中文普通话音色（播客核心选择）

| ShortName | 角色名 | 性别 | 音色特点 | ✅ 适合播客场景 | ❌ 不适合场景 |
| --- | --- | --- | --- | --- | --- |
| **zh-CN-YunyangNeural** | 云扬 | 男 | 新闻播报腔，专业稳重，中性客观 | 科技解读、财经分析、时事评论、知识科普 | 轻松闲聊、情感故事、娱乐八卦 |
| **zh-CN-YunxiNeural** | 云希 | 男 | 阳光活泼，年轻化，邻家大男孩 | 生活方式、旅行分享、产品测评、轻科普 | 严肃新闻、商业深度、学术讲座 |
| **zh-CN-XiaoxiaoNeural** | 晓晓 | 女 | 温暖亲和，微甜系，治愈感强 | 情感话题、文化艺术、生活美学、心理健康 | 硬核科技、金融投资、竞技体育 |
| **zh-CN-XiaohanNeural** | 晓涵 | 女 | 知性成熟，端庄大方 | 商业访谈、女性话题、职场成长、读书分享 | 二次元、游戏电竞、街头文化 |
| **zh-CN-XiaomoNeural** | 晓墨 | 女 | 沉稳低沉，职场精英感 | 深度访谈、行业洞察、领导力话题 | 萌系内容、青春校园 |
| **zh-CN-YunjianNeural** | 云健 | 男 | 激情澎湃，力量感强 | 体育赛事、创业故事、励志鸡汤 | 冥想放松、ASMR、睡前故事 |
| **zh-CN-YunxiaNeural** | 云夏 | 男 | 可爱孩子气，少年感 | 动漫讨论、校园话题、二次元文化 | 商业财经、严肃时政 |
| **zh-CN-XiaoyiNeural** | 晓伊 | 女 | 活泼可爱，元气少女 | 美妆时尚、美食探店、宠物话题 | 学术讲座、政策解读 |

---

## 推荐播客组合（按主题）

| 播客类型 | 推荐组合 | 理由 |
| --- | --- | --- |
| **科技/数码** | 云扬（男）+ 晓涵（女） | 云扬的专业感 + 晓涵的知性，适合深度解读 |
| **商业/财经** | 云扬（男）+ 晓墨（女） | 双方都偏成熟稳重，契合商业严肃调性 |
| **生活方式** | 云希（男）+ 晓晓（女） | 阳光活泼 + 温暖治愈，轻松亲和 |
| **情感/心理** | 晓晓（女）+ 云希（男） | 温暖倾听者 + 阳光陪伴者 |
| **体育/电竞** | 云健（男）+ 晓伊（女） | 激情解说 + 元气助攻 |
| **文化/读书** | 晓涵（女）+ 云扬（男） | 知性优雅 + 稳重播报 |
| **严肃新闻** | 云扬（男）+ 晓墨（女） | 双方都偏播音腔，客观中立 |

---

## 方言/地区音色（特色播客）

| ShortName | 角色名 | 方言 | 播客场景建议 |
| --- | --- | --- | --- |
| zh-CN-liaoning-XiaobeiNeural | 晓北 | 东北话 | 喜剧脱口秀、方言文化、搞笑段子 |
| zh-CN-shaanxi-XiaoniNeural | 晓妮 | 陕西话 | 地方文化、美食探店、方言特色内容 |

---

## 完整音色列表（备查）

| ShortName | RoleName | Locale | Gender | Remark |
| --- | --- | --- | --- | --- |
| zh-HK-HiuGaaiNeural | 晓佳 | zh-HK | Chinese (Cantonese) | Female | 粤语女声，友好正式 |
| zh-HK-HiuMaanNeural | 晓曼 | zh-HK | Chinese (Cantonese) | Female | 粤语女声，友好日常 |
| zh-HK-WanLungNeural | 云龙 | zh-HK | Chinese (Cantonese) | Male | 粤语男声，沉稳 |
| zh-TW-HsiaoChenNeural | 晓臻 | zh-TW | Chinese (Taiwan) | Female | 台湾国语女声，温柔自然 |
| zh-TW-HsiaoYuNeural | 晓雨 | zh-TW | Chinese (Taiwan) | Female | 台湾国语女声，年轻活泼 |
| zh-TW-YunJheNeural | 云哲 | zh-TW | Chinese (Taiwan) | Male | 台湾国语男声，稳重 |
| en-US-AriaNeural | Aria | en-US | English (US) | Female | 通用多用途女声，微软代表声音之一 |
| en-US-AnaNeural | Ana | en-US | English (US) | Female (Child) | 童声，适合儿童向内容/动画 |
| en-US-ChristopherNeural | Christopher | en-US | English (US) | Male | 沉稳成熟男声，适合叙述/专业解说 |
| en-US-EricNeural | Eric | en-US | English (US) | Male | 清晰中性男声，通用场景 |
| en-US-GuyNeural | Guy | en-US | English (US) | Male | 活力男声，适合广告/新闻 |
| en-US-JennyNeural | Jenny | en-US | English (US) | Female | 通用女声，微软Cortana同源声音 |
| en-US-MichelleNeural | Michelle | en-US | English (US) | Female | 自然流畅女声，适合叙述/有声书 |
| en-US-RogerNeural | Roger | en-US | English (US) | Male | 成熟男中音，适合正式场合 |
| en-US-SteffanNeural | Steffan | en-US | English (US) | Male | 专业男声，叙述/播报 |
| en-GB-LibbyNeural | Libby | en-GB | English (UK) | Female | 英式女声，年轻自然 |
| en-GB-MaisieNeural | Maisie | en-GB | English (UK) | Female (Child) | 童声，适合儿童向内容 |
| en-GB-RyanNeural | Ryan | en-GB | English (UK) | Male | 英式男声 |
| en-GB-SoniaNeural | Sonia | en-GB | English (UK) | Female | 英式女声代表音，新闻/日常 |
| en-GB-ThomasNeural | Thomas | en-GB | English (UK) | Male | 英式男声，稳重正式 |
| en-AU-NatashaNeural | Natasha | en-AU | English (Australia) | Female | 澳洲英语女声，自然清晰 |
| en-AU-WilliamNeural | William | en-AU | English (Australia) | Male | 澳洲英语男声，稳重 |
| en-CA-ClaraNeural | Clara | en-CA | English (Canada) | Female | 加拿大英语女声，自然亲和 |
| en-CA-LiamNeural | Liam | en-CA | English (Canada) | Male | 加拿大英语男声，沉稳 |
| en-HK-SamNeural | Sam | en-HK | English (Hong Kong) | Male | 香港英语男声 |
| en-HK-YanNeural | Yan | en-HK | English (Hong Kong) | Female | 香港英语女声 |
| en-IN-NeerjaNeural | Neerja | en-IN | English (India) | Female | 印度英语女声，微软印度代表音 |
| en-IN-PrabhatNeural | Prabhat | en-IN | English (India) | Male | 印度英语男声 |
| en-IE-ConnorNeural | Connor | en-IE | English (Ireland) | Male | 爱尔兰英语男声 |
| en-IE-EmilyNeural | Emily | en-IE | English (Ireland) | Female | 爱尔兰英语女声 |
| en-KE-AsiliaNeural | Asilia | en-KE | English (Kenya) | Female | 肯尼亚英语女声 |
| en-KE-ChilembaNeural | Chilemba | en-KE | English (Kenya) | Male | 肯尼亚英语男声 |
| en-NZ-MitchellNeural | Mitchell | en-NZ | English (New Zealand) | Male | 新西兰英语男声 |
| en-NZ-MollyNeural | Molly | en-NZ | English (New Zealand) | Female | 新西兰英语女声 |
| en-NG-AbeoNeural | Abeo | en-NG | English (Nigeria) | Male | 尼日利亚英语男声 |
| en-NG-EzinneNeural | Ezinne | en-NG | English (Nigeria) | Female | 尼日利亚英语女声 |
| en-PH-JamesNeural | James | en-PH | English (Philippines) | Male | 菲律宾英语男声 |
| en-PH-RosaNeural | Rosa | en-PH | English (Philippines) | Female | 菲律宾英语女声 |
| en-SG-LunaNeural | Luna | en-SG | English (Singapore) | Female | 新加坡英语女声 |
| en-SG-WayneNeural | Wayne | en-SG | English (Singapore) | Male | 新加坡英语男声 |
| en-ZA-LeahNeural | Leah | en-ZA | English (South Africa) | Female | 南非英语女声 |
| en-ZA-LukeNeural | Luke | en-ZA | English (South Africa) | Male | 南非英语男声 |
| en-TZ-ElimuNeural | Elimu | en-TZ | English (Tanzania) | Male | 坦桑尼亚英语男声 |
| en-TZ-ImaniNeural | Imani | en-TZ | English (Tanzania) | Female | 坦桑尼亚英语女声 |
