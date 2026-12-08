import random
import re

class MiniLLM:

    def __init__(self):
        self.tri = {}
        self.bi = {}
        self.uni = {}
        self.starts = []
        self.phrases = []
        self.sections = {}

    def train(self, filename):
        f = open(filename, encoding="utf-8")
        lines = f.readlines()
        f.close()

        tema = "ОБЩЕЕ"
        for line in lines:
            line = line.strip()
            if not line:
                continue
            if line.startswith("#"):
                continue
            if line.startswith("==") and line.endswith("=="):
                tema = line.strip("= ").strip()
                self.sections[tema] = self._pustaya_model()
                continue

            slova = self._tokens(line)
            if len(slova) < 3:
                continue

            self._dobav(self.tri, self.bi, self.uni, self.starts, slova)
            self.phrases.append(line)

            if tema not in self.sections:
                self.sections[tema] = self._pustaya_model()
            s = self.sections[tema]
            self._dobav(s["tri"], s["bi"], s["uni"], s["starts"], slova)
            s["phrases"].append(line)

        print("MiniLLM обучилась, предложений в корпусе:", len(self.phrases))

    def _pustaya_model(self):
        return {"tri": {}, "bi": {}, "uni": {}, "starts": [], "phrases": []}

    def _dobav(self, tri, bi, uni, starts, slova):
        starts.append(slova[0])
        for i, s in enumerate(slova):
            uni[s] = uni.get(s, 0) + 1
            if i + 1 < len(slova):
                if s not in bi:
                    bi[s] = {}
                bi[s][slova[i + 1]] = bi[s].get(slova[i + 1], 0) + 1
        for i in range(len(slova) - 2):
            key = (slova[i], slova[i + 1])
            if key not in tri:
                tri[key] = {}
            tri[key][slova[i + 2]] = tri[key].get(slova[i + 2], 0) + 1

    def generate(self, text, tema=None, n_predlozheniy=2, max_slov=30):
        if tema and tema in self.sections:
            model = self.sections[tema]
        else:
            model = {"tri": self.tri, "bi": self.bi, "uni": self.uni,
                     "starts": self.starts, "phrases": self.phrases}

        seed = self._tokens(text)

        result = []
        for i in range(n_predlozheniy):
            predlozhenie = self._gen_predlozhenie(model, seed, max_slov)
            if predlozhenie:
                result.append(predlozhenie)
                seed = seed + self._tokens(predlozhenie)

        text = self._krasivo(" ".join(result))

        if len(re.findall(r"[а-яё]", text)) < 10:
            phrases = model["phrases"]
            text = random.choice(phrases) if phrases else ""

        return text

    def _gen_predlozhenie(self, model, seed, max_slov):
        tri = model["tri"]
        bi = model["bi"]
        uni = model["uni"]
        starts = model["starts"]

        vihod = []
        if len(seed) >= 2 and (seed[-2], seed[-1]) in tri:
            slova = list(seed[-2:])
        elif len(seed) >= 1 and seed[-1] in bi:
            slova = [seed[-1]]
        else:
            if not starts:
                return ""
            pervoe = random.choice(starts)
            vihod = [pervoe]
            slova = [pervoe]

        for n in range(max_slov):
            next_slovo = self._next_slovo(tri, bi, uni, slova)
            if next_slovo is None:
                break
            if next_slovo in ".!?" and len(vihod) < 3:
                next_slovo = self._next_slovo(tri, bi, uni, slova, zapret=next_slovo)
                if next_slovo is None:
                    break
            vihod.append(next_slovo)
            slova.append(next_slovo)
            if next_slovo in ".!?":
                break

        return " ".join(vihod)

    def _next_slovo(self, tri, bi, uni, slova, zapret=None):
        if len(slova) >= 2 and (slova[-2], slova[-1]) in tri:
            w = self._vibor(tri[(slova[-2], slova[-1])], zapret)
            if w:
                return w
        if len(slova) >= 1 and slova[-1] in bi:
            w = self._vibor(bi[slova[-1]], zapret)
            if w:
                return w
        if uni:
            w = self._vibor(uni, zapret)
            if w:
                return w
        return None

    def _vibor(self, chasti, zapret=None):
        spisok = []
        for slovo, k in chasti.items():
            if slovo != zapret:
                spisok = spisok + [slovo] * k
        if not spisok:
            return None
        return random.choice(spisok)

    def _tokens(self, text):
        text = text.lower().replace("\n", " ")
        return re.findall(r"[а-яёa-z0-9]+|[.,!?;:]", text)

    def _krasivo(self, text):
        text = re.sub(r"\s+([.,!?;:])", r"\1", text)
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            return text
        text = text[:1].upper() + text[1:]
        text = re.sub(r"([.!?]\s+)([а-яё])", lambda m: m.group(1) + m.group(2).upper(), text)
        if text[-1] not in ".!?":
            text = text + "."
        return text

if __name__ == "__main__":
    llm = MiniLLM()
    llm.train("corpus.txt")
    print("ТЕСТ генерации:")
    print("1:", llm.generate("МГТУ им. Баумана", tema="IT", n_predlozheniy=2))
    print("2:", llm.generate("Лечебное дело", tema="МЕДИЦИНА", n_predlozheniy=2))
    print("3:", llm.generate("Экономика", tema="ЭКОНОМИКА", n_predlozheniy=1))
    print("4:", llm.generate("университет", n_predlozheniy=2))
