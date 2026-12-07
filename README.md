![ATK N9 Ultra — Russian voice pack](docs/banner.png)

# ATK Neptune N9 Ultra — Russian voice pack
### Русская озвучка гарнитуры ATK Neptune N9 Ultra

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB.svg?logo=python&logoColor=white)](https://www.python.org/)
[![Platform Windows](https://img.shields.io/badge/platform-Windows-0078D6.svg)](#)
[![Verified on hardware](https://img.shields.io/badge/verified-ATK%20N9%20Ultra%20%C2%B7%20JL701N-success)](#)
[![Release](https://img.shields.io/github/v/release/redzonstyle/atk-n9-ultra-ru-voice?label=download)](https://github.com/redzonstyle/atk-n9-ultra-ru-voice/releases/latest)

> ### ⬇️ [Скачать готовую прошивку и утилиту / Download firmware + flasher](https://github.com/redzonstyle/atk-n9-ultra-ru-voice/releases/latest)
> `ATK-N9-Ultra-RU-voice.ufw` · `ATK-Firmware-Upgrade-Utility-1.4.43.exe` · архив превью всех фраз · SHA-256 в описании релиза

**EN** — Tooling and field notes for unpacking, translating and repacking the voice
prompts of a **JieLi JL701N** gaming headset. Verified on the ATK Neptune N9 Ultra:
18 spoken prompts, 14 of them replaced with a neural Russian voice, flashed and
checked on real hardware.

**RU** — Инструменты и разбор формата для распаковки, перевода и пересборки голосовых
подсказок гарнитуры на чипе **JieLi JL701N**. Проверено на ATK Neptune N9 Ultra:
18 подсказок, 14 заменены на русскую озвучку (нейроголос), прошито и проверено на
реальном устройстве.

---

## Содержание / Table of contents

- [Что это даёт](#что-это-даёт--what-it-does)
- [Как это устроено](#как-это-устроено--how-it-works)
- [Состав репозитория](#состав-репозитория--repository-layout)
- [Где взять файлы](#где-взять-файлы--where-to-get-the-files)
- [Быстрый старт](#быстрый-старт--quick-start)
- [Прошивка](#прошивка--flashing)
- [Ограничения](#ограничения--caveats)
- [Документация](#документация--documentation)
- [Правовые заметки](#правовые-заметки--legal)

---

## Что это даёт / What it does

Гарнитура «говорит» короткими подсказками. Их можно заменить на любой язык —
меняется только текст в карте фраз, формат остаётся родным.

| Событие / Event | Было (EN) | Стало (RU) |
|---|---|---|
| подключение донгла | Connected | **Подключено** |
| потеря связи | Disconnected | **Отключено** |
| низкий заряд | Low battery | **Мало заряда** |
| выключение | Power off | **Выключение** |
| смена режима | Bluetooth | **Блютус** |
| включение | Power on | **Включение** |
| сопряжение | Pairing | **Сопряжение** |
| микрофон | Mic on / Mic off | **Микрофон включён / выключен** |
| USB-режим | PC mode | **Режим ПК** |
| самоконтроль | Monitoring on / off | **Мониторинг включён / выключен** |
| пространственный звук | Spatial audio | **Объёмный звук** |
| эквалайзер | Normal mode | **Обычный режим** |

`ring` (мелодия), `koko` (тишина) и `vol_max` / `vol_min` (пики) — не голос,
их не трогаем.

---

## Как это устроено / How it works

```mermaid
flowchart LR
    A[.ufw package] --> B[UFW header + entry table<br/>ENC cipher, key 0xFFFF]
    B --> C[flash.bin<br/>SFC cipher, chip key]
    C --> D[JLFS: app.bin, tone/, cfg files]
    D --> E[tone/*.msbc<br/>58-byte frames · 120 samples · 16 kHz]
    E --> F[JieLi msbc decode/encode]
    F --> G[TTS voice pack]
    G --> H[recompute all CRC layers]
    H --> A
```

- Контейнер `.ufw`: заголовок и таблица записей обфусцированы 16-битным LFSR-шифром
  (`ENC`, ключ `0xFFFF`), `flash.bin` — позиционно-зависимым `SFC` с ключом чипа.
- Внутри `flash.bin` — файловая система JLFS: `app.bin`, ресурсы и папка `tone`
  с подсказками в формате mSBC (58 байт на кадр = 120 сэмплов = 7,5 мс при 16 кГц).
- **Криптоподписи нет** — только CRC16 на каждом уровне, поэтому пересобранный
  образ с пересчитанными CRC устройство принимает.

Подробности: [docs/FORMAT.md](docs/FORMAT.md).

---

## Состав репозитория / Repository layout

| Путь | Что это |
|---|---|
| `tools/jltech.py` | шифры JieLi: ENC / SFC / CRC16 / chipkey |
| `tools/ufw.py` | парсер и сборщик UFW + JLFS + папки `tone` |
| `tools/extract.py` | распаковать `.ufw` (всё, только озвучку или только flash) |
| `tools/build.py` | пересобрать `.ufw` с заменой/изменением размеров подсказок |
| `tools/voice_pack.py` | текст → нейроголос → mSBC → готовый `.ufw` |
| `tools/previews.py` | декодировать подсказки в WAV для прослушивания |
| `docs/FORMAT.md` | разбор формата по слоям, с экспериментами |
| `docs/GUIDE.ru.md` | **полный гайд по-русски**: от Python до прошивки и отката |
| `docs/GUIDE.md` | full guide in English |
| `examples/voice_map_ru.json` | карта русских фраз |

---

## Где взять файлы / Where to get the files

Репозиторий **не содержит** прошивок, утилиты обновления и кодеков — их нужно
взять у производителей. Ниже — откуда именно.

| Что нужно | Где взять |
|---|---|
| **Официальная прошивка гарнитуры** (`.ufw`) и **утилита обновления** | Портал загрузок ATK: **[desktop.vxe.com/download](https://desktop.vxe.com/download)** (→ `desktop.atkgear.com`). Плюс: страница поддержки [atk.store](https://www.atk.store), обновление прошивки в **ATK HUB**, документация ATK на Yuque — например [инструкция по смене языка озвучки N9](https://www.yuque.com/yunyanyingraorenjian/atk/le80tymurmf7q6d6). |
| **Утилита обновления (зеркало)** | [ATK-Firmware-Upgrade-Utility-1.4.43.exe](https://github.com/redzonstyle/atk-n9-ultra-ru-voice/releases/download/v1.0/ATK-Firmware-Upgrade-Utility-1.4.43.exe) — тот же файл из архива ATK, хеш ниже |
| **Кодеки JieLi** `msbc_encode.exe` / `msbc_decode.exe` | Публичное зеркало SDK на gitee: [silanwireless/fw-AC63_BT_SDK → `cpu/br23/tools/bluetooth/standard/AC695X_config_tool/conf/source/tone/`](https://gitee.com/silanwireless/fw-AC63_BT_SDK/tree/master/cpu/br23/tools/bluetooth/standard/AC695X_config_tool/conf/source/tone) |
| **Полный тулчейн JieLi** (JLStudio, конфигураторы, кодеки) | Официальный пакетный менеджер JieLi: [pkgman.jieliapp.com/s/pkgmanoffline](http://pkgman.jieliapp.com/s/pkgmanoffline) |
| **Готовая русская прошивка** | Есть в [Releases](https://github.com/redzonstyle/atk-n9-ultra-ru-voice/releases/latest) — собрана из официальной EN-прошивки ATK. Если хотите собрать сами (под свою модель/версию) — см. «Быстрый старт». |

**EN** — This repository ships **no official firmware, no upgrade utility and no
JieLi binaries**. Get the official `.ufw` + utility from ATK (support page, ATK HUB,
or their Yuque docs), the mSBC codecs from a JieLi SDK mirror, and either take the
prebuilt Russian image from [Releases](https://github.com/redzonstyle/atk-n9-ultra-ru-voice/releases/latest)
or build your own from your own firmware.

### Прошивальщик / The flasher

**⬇️ [Скачать `ATK-Firmware-Upgrade-Utility-1.4.43.exe`](https://github.com/redzonstyle/atk-n9-ultra-ru-voice/releases/download/v1.0/ATK-Firmware-Upgrade-Utility-1.4.43.exe)** — зеркало в релизе (6,9 МБ).

Оригинал — на портале загрузок ATK: [desktop.vxe.com/download](https://desktop.vxe.com/download).
Утилита всегда идёт **внутри архива с прошивкой**, отдельной страницы «скачать
прошивальщик» у ATK нет.

Это **официальный файл ATK**, он не наш; зеркало сделано для удобства. Перед
запуском сверьте контрольную сумму:

| Файл | Размер | SHA-256 |
|---|---|---|
| `ATK-Firmware-Upgrade-Utility-1.4.43.exe` | 6 940 056 Б | `5B7FDB52C158EE89F105198DCEF6669E02AC331C961958FE83DA17215064DAD3` |

```powershell
Get-FileHash .\ATK-Firmware-Upgrade-Utility-1.4.43.exe -Algorithm SHA256
```


---

## Быстрый старт / Quick start

```bash
# 1. распаковать свою официальную прошивку
python tools/extract.py ATK-N9-Ultra-headset-EN-voice-20251029.ufw out/

# 2. послушать оригинальные подсказки (нужен msbc_decode.exe, см. ниже)
python tools/previews.py ATK-N9-Ultra-headset-EN-voice-20251029.ufw preview/ \
    --decoder C:/jltools/msbc_decode.exe

# 3. собрать русский пакет
pip install edge-tts numpy
python tools/voice_pack.py \
    --base ATK-N9-Ultra-headset-EN-voice-20251029.ufw \
    --map examples/voice_map_ru.json \
    --encoder C:/jltools/msbc_encode.exe \
    --out ATK-N9-Ultra-RU.ufw
```

Скрипт сам синтезирует фразы, подгонит их под бюджет папки `tone`, закодирует
родным кодеком, пересоберёт контейнер и проверит все CRC.

> Кодеки `msbc_encode.exe` / `msbc_decode.exe` лежат в конфигурационных
> инструментах JieLi SDK (публичное зеркало: `silanwireless/fw-AC63_BT_SDK`,
> путь `cpu/br23/tools/bluetooth/standard/AC695X_config_tool/conf/source/tone/`).
> Здесь они не распространяются — это собственность JieLi.

---

## Прошивка / Flashing

1. Полностью закрыть ATK HUB (включая трей).
2. Отключить донгл и USB-кабель; гарнитура включена, режим 2.4G.
3. **5 быстрых нажатий** питания → индикатор фиолетовый.
4. Подключить кабель USB → Type-C, нажать питание **1 раз**.
5. `ATK-Firmware-Upgrade-Utility-*.exe` → **Open** → ваш `.ufw`.
6. Проверить `Firmware PID` = `Device PID` (у N9 Ultra это `BBH881`), затем **Update**.

Откат — прошить оригинальный `.ufw` тем же способом.
Пошагово с картинками состояний: [docs/GUIDE.ru.md](docs/GUIDE.ru.md).

---

## Ограничения / Caveats

- Папка `tone` имеет **фиксированный общий размер** (124 112 байт на этой модели).
  Длинные фразы компенсируются короткими; при переполнении скрипт равномерно
  ускоряет речь — лучше сократить текст, чем ускорять.
- Аббревиатуры TTS читает плохо: «вкл» → «включить». Пишите полные слова.
- Подсказка «Режим ПК» может не звучать в USB-режиме — особенность прошивки,
  правкой озвучки не лечится.
- Прошивка донгла (`BBH871`) на язык не влияет: она нужна только для
  выравнивания версий.

---

## Документация / Documentation

- 📘 [docs/GUIDE.ru.md](docs/GUIDE.ru.md) — полный гайд по-русски (14 разделов,
  таблица слотов, диагностика).
- 📗 [docs/GUIDE.md](docs/GUIDE.md) — the same guide in English.
- 🔬 [docs/FORMAT.md](docs/FORMAT.md) — формат по слоям: контейнер, шифры, JLFS,
  папка `tone`, CRC, и что не сработало.
- 🧩 [examples/voice_map_ru.json](examples/voice_map_ru.json) — карта фраз.

---

## Правовые заметки / Legal

Код и документация — **MIT** ([LICENSE](LICENSE)).

Здесь **нет** прошивок ATK, утилиты обновления и бинарников JieLi: для работы нужны
ваши собственные официальные файлы. Модификация собственного устройства — ваша
ответственность; неудачная прошивка может сделать гарнитуру нерабочей до повторной
прошивки.

---

## Credits

- Шифры и CRC JieLi — проект [`jl-misctools`](https://github.com/ElectronicCats/jieli-ble-badge-research) (MIT).
- Разбор формата и инструменты — сделаны при переводе ATK Neptune N9 Ultra.
- Голос — Microsoft Edge TTS (`ru-RU-SvetlanaNeural`).
