const GabayAccessibility = {

    currentSpeech: null,

    languageLocales: {
        en: "en-US",
        fil: "fil-PH",
        ceb: "ceb-PH",
        ilo: "ilo-PH",
        hil: "hil-PH",
        war: "war-PH",
        pam: "pam-PH",
        pag: "pag-PH",
        bik: "bik-PH",
        zh: "zh-CN",
        "zh-TW": "zh-TW",
        ja: "ja-JP",
        ko: "ko-KR",
        th: "th-TH",
        vi: "vi-VN",
        id: "id-ID",
        ms: "ms-MY",
        hi: "hi-IN",
        es: "es-ES",
        fr: "fr-FR",
        de: "de-DE",
        it: "it-IT",
        pt: "pt-PT",
        ar: "ar-SA",
        ru: "ru-RU",
        nl: "nl-NL",
        tr: "tr-TR"
    },

    setStatus(message) {
        const status = document.getElementById("ttsStatus");

        if (status) {
            status.textContent = message;
        }
    },

    speak(text, language = "en", rate = 1) {

        if (!("speechSynthesis" in window)) {
            this.setStatus("Text-to-speech is not supported.");
            return;
        }

        if (!text || !text.trim()) {
            this.setStatus("There is no text to read.");
            return;
        }

        window.speechSynthesis.cancel();

        const locale = this.languageLocales[language] || language;

        const voices = window.speechSynthesis.getVoices();

        const voice = voices.find(
            v => v.lang.toLowerCase() === locale.toLowerCase()
        ) || voices.find(
            v => v.lang.toLowerCase().split("-")[0] ===
                 locale.toLowerCase().split("-")[0]
        );

        if (!voice) {
            this.setStatus(
                "No compatible voice is available for this language."
            );
            return;
        }

        const speech = new SpeechSynthesisUtterance(text);

        speech.lang = locale;
        speech.voice = voice;
        speech.rate = Math.min(2, Math.max(0.5, Number(rate) || 1));
        speech.pitch = 1;
        speech.volume = 1;

        speech.onstart = () => {
            this.setStatus("Reading aloud...");
        };

        speech.onend = () => {
            this.setStatus("Finished reading.");
        };

        speech.onerror = (event) => {
            if (event.error !== "canceled" &&
                event.error !== "interrupted") {
                this.setStatus("Unable to read: " + event.error);
            }
        };

        this.currentSpeech = speech;

        window.speechSynthesis.speak(speech);
    },

    pause() {
        if ("speechSynthesis" in window &&
            window.speechSynthesis.speaking) {

            window.speechSynthesis.pause();
            this.setStatus("Paused.");
        }
    },

    resume() {
        if ("speechSynthesis" in window &&
            window.speechSynthesis.paused) {

            window.speechSynthesis.resume();
            this.setStatus("Reading aloud...");
        }
    },

    stop() {
        if ("speechSynthesis" in window) {
            window.speechSynthesis.cancel();
            this.currentSpeech = null;
            this.setStatus("Stopped.");
        }
    },

    getAvailableVoices() {
        if (!("speechSynthesis" in window)) {
            return [];
        }

        return window.speechSynthesis.getVoices().map(voice => ({
            name: voice.name,
            language: voice.lang,
            local: voice.localService
        }));
    },

    setTextSize(size) {

        const sizes = {
            small: "0.875rem",
            normal: "1rem",
            large: "1.25rem",
            extraLarge: "1.5rem"
        };

        if (!Object.hasOwn(sizes, size)) {
            return;
        }

        document.documentElement.style.setProperty(
            "--accessible-font-size",
            sizes[size]
        );

        localStorage.setItem("gabayaral_text_size", size);
    },

    restoreTextSize() {
        const size = localStorage.getItem(
            "gabayaral_text_size"
        ) || "normal";

        this.setTextSize(size);
    }
};

document.addEventListener("DOMContentLoaded", () => {

    GabayAccessibility.restoreTextSize();

    if ("speechSynthesis" in window) {

        window.speechSynthesis.getVoices();

        window.speechSynthesis.addEventListener(
            "voiceschanged",
            () => {
                console.log(
                    "Available voices:",
                    GabayAccessibility.getAvailableVoices()
                );
            }
        );
    }
});