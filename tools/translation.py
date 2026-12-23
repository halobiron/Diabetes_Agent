"""English to Vietnamese machine translation of KB passages, used only to find them.

The embedding model scores a passage lower when it is not in the language of the question. The
corpus collector therefore stores a translation next to each foreign passage and the retriever
indexes both. Users are always shown the original text: a machine translation can be wrong.
"""

import re

from agents.retriever import split_sentences

MODEL = "VietAI/envit5-translation"
BATCH = 48
MAX_TOKENS = 256
END, PAD = 1, 0  # special token ids of the T5 vocabulary; 2 is the unknown token


class Translator:
    """Runs only when the corpus is collected; the application never loads this model."""

    def __init__(self):
        import torch
        from huggingface_hub import hf_hub_download
        from sentencepiece import SentencePieceProcessor
        from transformers import AutoModelForSeq2SeqLM

        self.torch = torch
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        # Read directly: transformers 5 cannot build this model's tokenizer.
        self.pieces = SentencePieceProcessor(model_file=hf_hub_download(MODEL, "spiece.model"))
        self.model = AutoModelForSeq2SeqLM.from_pretrained(MODEL).to(self.device).eval()

    def sentences(self, texts):
        """Translations of `texts` in the same order; long ones first so batches pad little."""
        order = sorted(range(len(texts)), key=lambda i: len(texts[i]), reverse=True)
        translated = [""] * len(texts)
        for start in range(0, len(order), BATCH):
            chosen = order[start : start + BATCH]
            rows = [self.pieces.encode(f"en: {texts[i]}")[:MAX_TOKENS] + [END] for i in chosen]
            width = max(map(len, rows))
            ids = self.torch.tensor([row + [PAD] * (width - len(row)) for row in rows])
            with self.torch.no_grad():
                output = self.model.generate(
                    input_ids=ids.to(self.device),
                    attention_mask=(ids != PAD).long().to(self.device),
                    num_beams=2,
                    max_new_tokens=2 * width + 10,
                )
            for i, row in zip(chosen, output.tolist()):
                text = self.pieces.decode([t for t in row if 2 < t < self.pieces.get_piece_size()])
                translated[i] = re.sub(r"^vi: ", "", text)
        return translated

    def add_vietnamese(self, passages):
        """Set `section_vi` and `text_vi` on every passage, translating sentence by sentence."""
        parts = [[p["section"], *split_sentences(p["text"])] for p in passages]
        flat = iter(self.sentences([sentence for part in parts for sentence in part]))
        for passage, part in zip(passages, parts):
            section, *text = [next(flat) for _ in part]
            passage["section_vi"] = section.rstrip(".")
            passage["text_vi"] = " ".join(text)
