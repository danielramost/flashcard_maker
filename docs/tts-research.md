# German TTS research for the flashcard tool

Date of research and of all "accessed" stamps: **2026-11-21**.

Method note: pages were read with a fetch tool that returns a model-written summary of each page, not raw text. Figures marked **[verified]** were read from an official page (or, for Azure, Microsoft's public Retail Prices API). Figures marked **[snippet]** came from search-result snippets of the official page. Figures marked **[unverified]** could not be confirmed. Nothing was signed up for and no API keys were used. Google's and Azure's own pricing pages did not render their tables in the fetch tool, so those prices have weaker support (see the notes per provider).

## 1. Summary and recommendation

Sizes: the 101 Zahlen words (null ... einhundert, units before tens) total **1,201 characters** (1,302 if each word gets a trailing period). All "Zahlen" costs below use 1,302 characters. Phrases: 500,000 characters.

**Top 3**

1. **Azure AI Speech (de-DE neural / HD voices). Best overall, for both Zahlen and phrases.**
   - The F0 free tier gives 0.5M neural characters per month [verified, Azure pricing page, which shows the free tier but blank prices]. 500k characters of phrases would fit in one free month, or a few months if you stay under the quota.
   - Pay-as-you-go is about $15/M (Neural) and $22/M (HD) [verified, Azure Retail Prices API].
   - It has the strongest control surface of the three: full SSML with `prosody rate`, `break`, `phoneme` and `say-as` for the Standard/Neural voices. SSML support on the HD voices is less clear, so test it.
   - Many voices: de-DE, de-AT and de-CH.
   - Official Python SDK (`azure-cognitiveservices-speech`) and plain REST, with mp3 output.
   - Caveat: an Azure account is needed, and I could not verify whether F0 needs a credit card.
2. **Google Cloud Text-to-Speech (Chirp 3: HD and Neural2).**
   - Free tier of 1M characters per month for Neural2 and Chirp 3 HD [snippet]. Neural2 costs $16/M and Chirp 3 HD $30/M [snippet].
   - Neural2 supports SSML (rate, break, phoneme). **Chirp 3 HD does NOT support SSML or speaking rate** [verified, docs.cloud.google.com]. It does offer 30 German voices.
   - Use Chirp 3 HD for natural-sounding phrases and Neural2 when you need slow, controlled speech.
3. **ElevenLabs (Starter $6/month, or Creator).** Probably the most natural prosody of the commercial options, but 5 to 10 times the price per character, and the character accounting on its pages is inconsistent. Treat it as a quality benchmark and an optional premium for phrases only. The free plan is non-commercial only, which is probably fine for personal flashcards, but verify.

**Which for what**
- **Zahlen:** Azure Neural voices with SSML and a fixed `prosody rate` (for example -10%), for rhythm consistency. Batch-synthesise each word in isolation, with a fixed template. It is essentially free (about $0.02 even if paid).
- **Phrases:** Azure HD or Neural first, with Google Chirp 3 HD as the alternative. Decide after the blind test (section 4). If the user prefers a no-code GUI, HyperTTS at $5/month for 250k characters is the fallback, but it is weaker for a Python CLI.

**Do NOT build on:**
- **OpenAI TTS.** The current docs say that `tts-1`, `tts-1-hd` and `gpt-4o-mini-tts` are **deprecated and shut down on January 6, 2027** [verified, developers.openai.com], about six weeks from today. The suggested replacement is Realtime API-based, with a different workflow.
- **edge-tts and gTTS.** Unofficial, ToS and stability risk.

**Local fallback:** Piper (German voices, GPL-3.0 engine) runs on CPU and costs nothing. Quality is clearly below the cloud neural voices (anecdotal, not benchmarked here).

## 2. Comparison table

All prices in USD. "Zahlen" is 1,302 characters. "500k" is 500,000 characters. Costs are pay-as-you-go without the free tier, unless stated.

| Provider / tier | German voices (examples) | Price per 1M chars | Free tier | Zahlen cost | 500k cost | Rate / SSML | Output | Risk |
|---|---|---|---|---|---|---|---|---|
| Azure Neural (Standard in docs) | de-DE: Katja, Conrad, Amala, Bernd, Louisa and others; de-AT: Ingrid, Jonas; de-CH: Leni, Jan | $15 [verified, Retail Prices API] | 0.5M chars/month on F0 [verified] | $0.02 (free) | $7.50 (or $0 within the monthly free 0.5M) | Full SSML: rate, break, phoneme, say-as | mp3, wav, ogg and others | Low |
| Azure HD / Multilingual | de-DE: Seraphina and Florian (Dragon HD), Mia and Klaus (MAI-Voice-2), SeraphinaMultilingual, FlorianMultilingual | HD $22 [verified, Retail Prices API]; MAI HD / Flash price not found | Unclear whether HD is in F0 [unverified] | $0.03 | $11 | SSML on HD: partial, test | same | Low |
| Google Neural2 | de-DE Neural2 G (f), H (m), plus others | $16 [snippet] | 1M chars/month [snippet] | $0.02 | $8 ($0 within free) | SSML, rate, pitch | mp3, ogg_opus, linear16 | Low |
| Google Chirp 3: HD | 30 de-DE voices (names above in the list section) | $30 [snippet] (one stale snapshot said $16) | 1M chars/month [snippet] | $0.04 | $15 ($0 within free) | **No SSML, no rate** [verified] | mp3, ogg_opus, linear16 | Low |
| Google Gemini TTS | de-DE listed as GA; some models in preview | per token, not verified | n/a | n/a | n/a | Style prompt; no firm rate control | mp3, ogg_opus | Preview/changing; price changes flagged for 2027 [snippet] |
| Amazon Polly Neural | de-DE: Vicki, Daniel (also Generative) | $16 [verified] | 1M chars/month for the first 12 months [verified] | $0.02 | $8 | SSML (prosody partial, phoneme full) | mp3, ogg, pcm | Low |
| Amazon Polly Generative | de-DE: Vicki, Daniel, Lennart, Tina; de-AT: Hannah; de-CH: Sabrina | $30 [verified] | 100k chars/month for the first 12 months [verified] | $0.04 | $15 | SSML partial, phoneme partial | mp3, ogg | Low |
| Amazon Polly Standard | de-DE: Marlene, Vicki, Hans | $4 [verified] | 5M chars/month, ongoing per the page | $0.005 | $2 | full SSML | mp3, ogg | Low. Older, robotic quality (general knowledge) |
| OpenAI TTS | German works, but the voices are English-tuned | tts-1 $15, tts-1-hd $30 [verified]; gpt-4o-mini-tts is per token | none seen | about $0.02-0.04 | $7.50-15 | No speed parameter documented; prompt-based `instructions` | mp3, opus, aac, flac, wav, pcm | **Shut down Jan 6, 2027** [verified] |
| ElevenLabs | German voices across models v4, v3, Multilingual v2, Flash v2.5 | API $40-80 [verified, pricing/api page] | Free plan: 10,000 credits/month, non-commercial [verified] | $0.05-0.10 | $20-40 pay-go; plans: Creator $22 gives 121,000 credits on one page and 275,000 v4 characters on another (inconsistent) | No SSML documented on the models page; v3/v4 take audio tags; speed setting exists in the API (not verified here) | mp3 and others | Low/medium; prices and model names change often |
| HyperTTS membership (vocab.ai) | Routes to AWS, Google, Azure, Naver, ElevenLabs, OpenAI, Watson, Forvo | $5/month for 250k chars; top-up 600k for $17 [verified, vocab.ai signup + help pages] | free services: GoogleTranslate, eSpeak NG, Duden for single words [verified] | $0.00x-trivial | about $10 (2 months of the $5 plan) or about $14 via top-ups | per-add-on settings, GUI | stored in Anki | Third-party service |
| Piper (local) | de_DE voices: thorsten, thorsten_emotional, eva_k, karlsson, kerstin, mls, pavoque, ramona [verified, HF listing] | $0 | n/a | $0 | $0 | `length_scale`-style speed control (not verified here) | wav; mp3 via ffmpeg | Engine GPL-3.0; maintainer search ongoing [verified] |
| edge-tts | Edge online voices, same names as Azure Neural | $0 (unofficial) | n/a | $0 | $0 | `--rate`, `--pitch`, `--volume`; custom SSML blocked [verified] | mp3 | **High**: unofficial |
| gTTS | one generic German voice | $0 (unofficial) | n/a | $0 | $0 | `slow=True` only (not verified here) | mp3 | **High**: unofficial |

## 3. Per-provider notes

### Azure AI Speech
- **Voices** (read from Microsoft's language-support page [verified], https://learn.microsoft.com/en-us/azure/ai-services/speech-service/language-support?tabs=tts, accessed 2026-11-21; only the first 100k of 172k characters were read):
  - de-DE Neural HD (Dragon HD): `de-DE-Seraphina:DragonHDLatestNeural` (f), `de-DE-Florian:DragonHDLatestNeural` (m).
  - de-DE Neural HD (MAI-Voice-2): `de-DE-Klaus:MAI-Voice-2` (m), `de-DE-Mia:MAI-Voice-2` (f); Flash variants also exist.
  - de-DE Multilingual: `de-DE-SeraphinaMultilingualNeural`, `de-DE-FlorianMultilingualNeural`.
  - de-DE Standard (neural, older): Amala, Bernd, Christoph, Conrad, Elke, Gisela (child), Kasper, Katja, Killian, Klarissa, Klaus, Louisa, Maja, Ralf, Tanja.
  - de-AT: IngridNeural, JonasNeural. de-CH: LeniNeural, JanNeural.
- **Pricing:** https://azure.microsoft.com/en-us/pricing/details/cognitive-services/speech-services/ shows the F0 tier at 0.5M characters per month free, but its price cells were blank in the fetched version. The prices come from Microsoft's public Retail Prices API (https://prices.azure.com/api/retail/prices, filtered on Azure Speech, region westeurope, USD): "S1 Neural Text To Speech Characters" $15 per 1M, "Neural HD Text to Speech Characters" $22 per 1M, "S1 Text To Speech Characters" (non-neural) $4 per 1M. The page was truncated, so MAI-Voice-2 and Flash prices were not seen.
- **SSML:** https://learn.microsoft.com/en-us/azure/ai-services/speech-service/speech-synthesis-markup-voice (updated 2026-08-18 per the page metadata). It documents `prosody`, `break`, `phoneme` and `say-as`. The HD examples I saw use `mstts:express-as` styles; whether `prosody rate` works on Dragon HD or MAI voices needs a quick test.
- **Licence/ToS:** I did not fetch the Azure product terms. I could not verify permanent storage rights or restrictions. Treat as [unverified] and read the Azure AI Services terms before paying.
- **Python:** the official `azure-cognitiveservices-speech` SDK, or REST with an API key and region header. Output formats include mp3 (Anki-friendly). Rate limits not verified.
- **German quality:** no independent benchmark was found in this research. Anecdote only (not collected). Test blind.

### Google Cloud Text-to-Speech
- **Voices:** Chirp 3: HD de-DE, 30 voices. Female: Achernar, Aoede, Autonoe, Callirrhoe, Despina, Erinome, Gacrux, Kore, Laomedeia, Leda, Pulcherrima, Sulafat, Vindemiatrix, Zephyr. Male: Achird, Algenib, Algieba, Alnilam, Charon, Enceladus, Fenrir, Iapetus, Orus, Puck, Rasalgethi, Sadachbia, Sadaltager, Schedar, Umbriel, Zubenelgenubi. Neural2 de-DE G (female) and H (male), and a Polyglot-1 male voice [verified], https://docs.cloud.google.com/text-to-speech/docs/list-voices-and-types, accessed 2026-11-21; only the first 100k of 264k characters were read. No de-AT or de-CH was confirmed.
- **Chirp 3 HD limits:** "Does not support SSML, speaking rate, pitch" [verified, same page]. Studio and Neural2 and others support SSML.
- **Pricing:** https://cloud.google.com/text-to-speech/pricing rendered without its table in the fetch tool. Figures come from search snippets of that page's localized versions: Standard and WaveNet $4/M with 4M free, Neural2 $16/M with 1M free, Chirp 3 HD $30/M with 1M free; billing counts characters including spaces and SSML tags [snippet]. One stale Japanese snapshot showed $16 for Chirp 3 HD, so confirm on the live page.
- **Gemini TTS:** https://docs.cloud.google.com/text-to-speech/docs/gemini-tts lists de-DE as GA but the page is internally inconsistent about which models are preview vs GA. Pricing is per token and not verified. Not recommended for batch precision work until prices are clear.
- **Licence/ToS:** not fetched. [unverified].
- **Python:** the official `google-cloud-texttospeech` client; auth by service account or application default credentials (more setup than an API key). Output includes MP3 and OGG_OPUS.

### Amazon Polly
- **German voices** [verified], https://docs.aws.amazon.com/polly/latest/dg/available-voices.html, accessed 2026-11-21:
  - de-DE: Marlene (f, standard), Vicki (f, standard + neural + generative), Hans (m, standard), Daniel (m, neural + generative), Lennart (m, generative), Tina (f, generative).
  - de-AT: Hannah (f, neural + generative). de-CH: Sabrina (f, neural + generative).
- **Pricing** [verified], https://aws.amazon.com/polly/pricing/: Standard $4/M, Neural $16/M, Long-form $100/M, Generative $30/M. Free tier: Standard 5M/month, Neural 1M/month for the first 12 months, Generative 100k/month for the first 12 months. New AWS customers from 2025-07-15 may get up to $200 in credits.
- **SSML** [verified], https://docs.aws.amazon.com/polly/latest/dg/supportedtags.html: `break` and `phoneme` available on neural and generative (phoneme partial on generative); `prosody` only partial availability on neural and generative; `emphasis` not available on neural. Unsupported tags raise an error.
- **Python:** `boto3`, IAM credentials; mp3, ogg_vorbis, pcm.
- **Licence/ToS:** not fetched. [unverified].
- **German quality:** no benchmark found.

### OpenAI TTS
- https://developers.openai.com/api/docs/guides/text-to-speech (accessed 2026-11-21): `gpt-4o-mini-tts` is the current model, 13 voices, optimised for English, German works via Whisper-style language coverage; `instructions` parameter steers tone and speed; MP3 default; usage policy requires disclosing that the voice is AI-generated. **All three TTS models are shut down on 2027-01-06.**
- Pricing: https://developers.openai.com/api/docs/pricing: tts-1 $15/M chars, tts-1-hd $30/M chars; gpt-4o-mini-tts is per token.
- Verdict: do not build on it.

### ElevenLabs
- Models page (https://elevenlabs.io/docs/overview/models, accessed 2026-11-21): `eleven_v4` (90+ languages, German yes, 100,000 character limit), `eleven_v4_turbo`, `eleven_v3` (5,000 char limit), `eleven_multilingual_v2` (29 languages, 10,000), `eleven_flash_v2_5` (32 languages, 40,000, no number normalization by default; set `apply_text_normalization` to on). The docs recommend Multilingual v2 for content where number normalization matters.
- Plans (https://elevenlabs.io/pricing, accessed 2026-11-21): Free $0 with 10,000 credits; Starter $6 (30,000 credits; commercial licence is listed here); Creator $22 with 121,000 credits; Pro $99 with 600,000; Scale $299; Business $990. The API pricing page (https://elevenlabs.io/pricing/api) lists per-character API rates of $0.04-$0.08 per 1K (Flash/Turbo $40/M; Multilingual v2, v3, v4 $80/M) and says Creator includes 275,000 characters of v4. The two pages disagree; confirm what a "credit" costs per model before subscribing.
- ToS (https://elevenlabs.io/terms-of-use): free users may only use the services for non-commercial purposes; you retain rights in output; you may download output; no attribution requirement seen [verified from summary, not legal advice].
- Cost at 500k phrases: $40 pay-go on Multilingual v2, about $20 on Flash; roughly Pro-level subscription ($99) if bought as credits.
- Voice names: not collected. German quality: reputation is high (anecdotal, no benchmark collected here).

### HyperTTS (Anki add-on, vocab.ai)
- Site https://vocab.ai/hypertts (accessed 2026-11-21) says "20+ services, 1000's of voices", including Google Cloud, Azure, IBM Watson, Naver, Amazon, OpenAI, ElevenLabs, Collins, Forvo. Add-on is GPL-3.0 open source (https://github.com/Vocab-Apps/anki-hyper-tts). Release 3.1.0 (2026-04-19) added Gemini voices (from search snippet).
- Membership (https://www.vocab.ai/signup): $5/month for 250,000 characters (roughly 3,000-6,000 notes); some services count more per character: ElevenLabs x15, OpenAI x2, Naver x6, Azure x2 for CJK only. Prepaid top-up: 600k for $17, credits never expire (https://www.vocab.ai/tips/fix-insufficient-character-credit-error). Plans larger than $5 exist but their prices were not shown.
- Free options inside HyperTTS: GoogleTranslate, Duden (German, single words), eSpeak NG on Linux (https://www.vocab.ai/tips/free-services).
- **Outside the Anki GUI:** I found no evidence of an AnkiConnect interface or a public API for the add-on. It runs inside Anki. Not verified; ask the maintainer (help@mail.vocab.ai per their help page). However, the vocab.ai backend appears to issue an API key ("An API key is provided on the website after signup") that works inside "AwesomeTTS, HyperTTS and Language Tools". Whether that key can be called directly from Python is **unknown**.
- Terms for stored audio: not found on the pages read. [unverified].
- Cost of 500k phrase characters: about $10 (two months at $5, if standard-multiplier voices), versus $0 on Azure/Google free tiers directly.

### Piper (local)
- Engine: https://github.com/OHF-Voice/piper1-gpl, GPL-3.0, `pip install piper-tts`; the project says it is "looking for maintainers" (accessed 2026-11-21).
- German voices on Hugging Face (rhasspy/piper-voices, de/de_DE): eva_k, karlsson, kerstin, mls, pavoque, ramona, thorsten, thorsten_emotional [verified list]. Quality levels (low/medium/high) not read. Individual voice licences differ and were not checked; read each voice's model card before use.
- Hardware: no GPU assumed; Piper is designed for CPU. Speed figures not verified here.
- Quality: anecdotally clear but flatter than cloud neural voices; usable for numbers, weaker for natural sentence prosody. No benchmark collected.

### Other open-source options (leads only, from search results)
- **Kokoro-82M:** Apache-2.0, CPU-capable, but German support is **not confirmed** (model card says "multiple" languages). https://huggingface.co/hexgrad/Kokoro-82M
- **Qwen3-TTS (0.6B/1.7B):** reported Apache-2.0, 10 languages (AssemblyAI guide, secondary source). CPU suitability unverified.
- **KugelAudio:** 7B parameters, targets 24 European languages with strong German, MIT code (weights licence not stated), about 19 GB VRAM recommended, so effectively needs a GPU. https://github.com/Kugelaudio/kugelaudio-open
- **apptor-tiny-tts (German):** 4.5M parameters, one 21 MB ONNX file, CPU, Apache-2.0; trained on synthetic Qwen3-TTS audio; requires espeak-ng (GPL-3.0, separate process); quality likely lower (search snippet).
- Chatterbox multilingual: sources conflict on whether it is retired or MIT-licensed; unverified.
- Weight licences vary widely; check each model's weights licence separately.

### edge-tts
- https://github.com/rany2/edge-tts (accessed 2026-11-21). A Python module and CLI that uses Microsoft Edge's online TTS service without Edge. `--rate`, `--volume`, `--pitch` supported. README notes Microsoft blocks any SSML that Edge itself could not generate. GPL-3.0 files present.
- Risk, plainly: this is an unofficial use of an undocumented Microsoft endpoint. No Microsoft contract or SLA covers it and it can break or be blocked without notice. I did not find the ToS text; the README does not mention it. Voices are the same as Azure Neural, so Azure F0 gives the same sound legitimately.

### gTTS
- https://gtts.readthedocs.io/en/latest/ : "a Python library and CLI tool to interface with Google Translate's text-to-speech API". The pages read did not state disclaimers or ToS (not verified). It is an unofficial wrapper of an undocumented endpoint, with a single voice and limited control; can be rate-limited or break. HyperTTS lists "GoogleTranslate" as a free service too.

### Forvo and similar
- HyperTTS can pull Forvo (recorded native speakers) and Duden (single words). For numbers, a human recording would be ideal in principle, but number compounds like "einundzwanzig" may not all exist; availability, licence and consistency of rhythm across 101 items are unchecked. Mention only as an option.

## 4. Blind-listening test plan

Goal: pick one voice for Zahlen and one for phrases.

**Voices to test** (use the same text for all; two voices each, one male and one female where possible):
- Azure: `de-DE-ConradNeural` and `de-DE-KatjaNeural` (neural), `de-DE-Seraphina:DragonHDLatestNeural` and `de-DE-Florian:DragonHDLatestNeural` (HD), plus `de-DE-Mia:MAI-Voice-2`.
- Google: Chirp 3 HD `de-DE-Chirp3-HD-Kore` (f) and `...-Charon` (m) (voice-name pattern assumed from docs; verify); Neural2 G and H.
- Polly: Vicki (neural), Daniel (generative).
- ElevenLabs: free plan, one German voice on Multilingual v2 and v4 (voice names to be picked in the UI).
- Local: Piper `thorsten` as a baseline.
- Skip OpenAI (shutdown) and edge-tts/gTTS.

**Method:** generate each string as mp3 normalised to the same loudness; rename the files with random IDs; one session of A/B listening; note a score 1-5 for (a) clarity of the tricky contrast, (b) naturalness, (c) rhythm consistency across items. Re-listen the next day. For Azure and Google Neural2, also synthesise the Zahlen strings at the default rate and at -15% rate.

**15 sample strings** (12 numbers + phrases):

Numbers (synthesise each on its own, no digits in the text, so no number normalisation is involved):
1. `zwei`
2. `drei`
3. `sechzehn`
4. `sechzig`
5. `siebzehn`
6. `siebzig`
7. `einundzwanzig`
8. `dreißig`
9. `dreiunddreißig`
10. `einhundert`
11. `null`
12. `zwölf`

Phrases (include tenses, a modal, negation, and a verb with varied subjects):
13. `Ich habe gestern den ganzen Tag gearbeitet.` (Perfekt)
14. `Wir werden nächste Woche nach Berlin fahren.` (Futur)
15. `Er konnte das Problem leider nicht lösen.` (Präteritum, modal, negation)
16. `Möchtest du heute Abend mit uns essen gehen?` (modal, question)
17. `Ihr fahrt, sie fährt, du fährst, ich fahre.` (conjugation drill, tests stress on changing vowels; optional)

Also run one sample with digits (`21`) to see whether each service reads digits as a German number. This matters only if digits are ever sent to the API.

**Checks:** zwei vs. drei must be distinguishable at a normal rate; -zehn vs. -zig endings (sechzehn/sechzig, siebzehn/siebzig) must be clearly different; "dreißig" should end with /s/ and not be mistaken for "dreizig"; rhythm should be the same on 21 vs. 22; also whether "zwei" is rendered as "zwo" (some voices do this). Record which voices pass.

## 5. Open questions and uncertainties

1. **Google prices** are from search snippets, not the live table; confirm Neural2 $16/M and Chirp 3 HD $30/M plus the free-tier amounts on cloud.google.com/text-to-speech/pricing before relying on them.
2. **Azure:** whether F0 covers HD and MAI voices, whether F0 needs a card, and the exact price of MAI-Voice-2 and Flash voices are unknown. The ~$15 and ~$22 figures come from the Retail Prices API in one region.
3. **ToS and storage rights** for Azure, Google, Polly and HyperTTS were not read. The user needs permanent storage in personal Anki decks; this is normal for these services, but I did not verify it. ElevenLabs free tier is non-commercial only.
4. **HyperTTS:** no evidence of a programmatic API or AnkiConnect route; whether the vocab.ai API key can be called directly is unknown. The user's trial status and what the current tiers are beyond $5/250k were not found.
5. **ElevenLabs** credit/character accounting is inconsistent between its two pricing pages (and HyperTTS charges 15x for it).
6. **German quality** claims are not backed by any independent benchmark in this research; the blind test is the only real evidence.
7. **Chirp 3 HD speed control:** no rate or SSML, so slowing it needs post-processing (for example ffmpeg `atempo`), which may degrade quality.
8. **Open-source models** other than Piper were not tested and licences (especially of weights) are unverified.
9. **OpenAI** shutdown on 2027-01-06 comes from the OpenAI docs page; a Realtime-based replacement exists but was not evaluated.
10. Piper speed-control parameter names and per-voice licences need checking in its docs.
