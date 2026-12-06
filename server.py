import os
import re
import sqlite3
import uuid

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

from mini_llm import MiniLLM

load_dotenv()

app = FastAPI(title="University Bot API")


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

cache = {}

llm = MiniLLM()


PAPKA = os.path.dirname(os.path.abspath(__file__))
BAZA = os.path.join(PAPKA, "vuzi.db")


def _podkluchit():
    db = sqlite3.connect(BAZA)
    db.row_factory = sqlite3.Row
    return db


def vse_vuzy():
    db = _podkluchit()
    vuzy = {}
    for r in db.execute("SELECT * FROM vuzi"):
        v = dict(r)
        v["obsh"] = bool(v["obsh"])
        vuzy[v["id"]] = v
    db.close()
    return vuzy


def programmy_po_kodam(kody):
    if not kody:
        return []
    vmesto = ",".join("?" * len(kody))
    db = _podkluchit()
    progs = []
    for r in db.execute("SELECT * FROM programmy WHERE kod IN (" + vmesto + ")", kody):
        p = dict(r)
        p["bvi"] = bool(p["bvi"])
        p["ekzameny"] = [e.strip() for e in p["ekzameny"].split(",") if e.strip()]
        p["vybor"] = [e.strip() for e in p["vybor"].split(",") if e.strip()]
        progs.append(p)
    db.close()
    return progs


def vuz_po_imeni(kratko):
    db = _podkluchit()
    naiden = None
    for r in db.execute("SELECT * FROM vuzi"):
        if r["kratko"].strip().lower() == kratko.strip().lower():
            naiden = dict(r)
            break
    db.close()
    return naiden


def otzyvy_vuza(vuz_id):
    db = _podkluchit()
    plusy = []
    minusy = []
    for r in db.execute("SELECT tip, punkt FROM otzyvy WHERE vuz_id = ?", (vuz_id,)):
        if r["tip"] == "p":
            plusy.append(r["punkt"])
        else:
            minusy.append(r["punkt"])
    db.close()
    return plusy, minusy


EGE_KLYUCHI = {
    "русский язык": "russian",
    "математика": "math",
    "информатика": "informatics",
    "икт": "informatics",
    "физика": "physics",
    "химия": "chemistry",
    "биология": "biology",
    "история": "history",
    "обществознание": "social",
    "общество": "social",
}


NAPRAVLENIYA = {
    "IT и Программирование|Разработчик ПО": ["09.03.04", "09.03.01", "01.03.02"],
    "IT и Программирование|Веб-разработчик": ["09.03.04", "09.03.02", "09.03.03"],
    "IT и Программирование|ML-специалист / ИИ": ["01.03.02", "09.03.01", "02.03.02"],
    "IT и Программирование|Аналитик данных": ["01.03.05", "01.03.02", "09.03.03"],
    "IT и Программирование|Информационная безопасность": ["10.03.01", "10.05.01"],
    "IT и Программирование|Разработка игр": ["09.03.01", "09.03.04", "01.03.02"],
    "IT и Программирование|Сетевые технологии": ["02.03.03", "11.03.02", "11.03.01"],
    "IT и Программирование|ERP и 1С программирование": ["09.03.03", "09.03.04", "09.03.01"],
    "IT и Программирование|Не уверен(а)": ["09.03.01", "09.03.04", "01.03.02"],

    "Медицина (Врач)|Лечебное дело": ["31.05.01"],
    "Медицина (Врач)|Стоматология": ["31.05.03"],
    "Медицина (Врач)|Педиатрия": ["31.05.02"],
    "Медицина (Врач)|Фармация": ["33.05.01"],
    "Медицина (Врач)|Биоинженерия и биоинформатика": ["06.05.01", "19.03.01"],
    "Медицина (Врач)|Клиническая психология": ["37.05.01"],
    "Медицина (Врач)|Общественное здравоохранение": ["32.05.01", "31.05.01"],
    "Медицина (Врач)|Сестринское дело": ["34.03.01"],
    "Медицина (Врач)|Не уверен(а)": ["31.05.01"],

    "Инженерия и Техника|Машиностроение": ["15.03.01", "15.03.05", "15.03.02"],
    "Инженерия и Техника|Робототехника": ["15.03.06", "15.03.04", "15.03.03"],
    "Инженерия и Техника|Строительство": ["08.03.01", "08.05.01"],
    "Инженерия и Техника|Авиа- и ракетостроение": ["24.03.04", "24.03.01", "24.03.05"],
    "Инженерия и Техника|Энергетика и электротехника": ["13.03.02", "13.03.01", "14.03.01"],
    "Инженерия и Техника|Нанотехнологии": ["28.03.01", "28.03.02", "11.03.04"],
    "Инженерия и Техника|Транспортные системы": ["23.03.01", "23.03.02", "23.03.03"],
    "Инженерия и Техника|Архитектура": ["07.03.01", "07.03.03", "07.03.04"],
    "Инженерия и Техника|Не уверен(а)": ["15.03.01", "13.03.02", "08.03.01"],

    "Экономика и Бизнес|Финансы и кредит": ["38.03.01", "38.03.05"],
    "Экономика и Бизнес|Менеджмент": ["38.03.02"],
    "Экономика и Бизнес|Маркетинг и реклама": ["42.03.01", "38.03.06"],
    "Экономика и Бизнес|Бухучет и аудит": ["38.03.01", "38.03.07"],
    "Экономика и Бизнес|Управление персоналом (HR)": ["38.03.03"],
    "Экономика и Бизнес|Мировая экономика": ["38.03.01", "41.03.05"],
    "Экономика и Бизнес|Бизнес-информатика": ["38.03.05"],
    "Экономика и Бизнес|Логистика": ["38.03.06", "23.03.01"],
    "Экономика и Бизнес|Не уверен(а)": ["38.03.01", "38.03.02"],

    "Гуманитарные науки|Юриспруденция": ["40.03.01"],
    "Гуманитарные науки|Лингвистика и перевод": ["45.03.02", "45.03.01", "45.05.01"],
    "Гуманитарные науки|Психология": ["37.03.01"],
    "Гуманитарные науки|Социология": ["39.03.01"],
    "Гуманитарные науки|Международные отношения": ["41.03.05"],
    "Гуманитарные науки|История": ["46.03.01"],
    "Гуманитарные науки|Журналистика и PR": ["42.03.02", "42.03.01"],
    "Гуманитарные науки|Дизайн": ["54.03.01"],
    "Гуманитарные науки|Не уверен(а)": ["40.03.01", "37.03.01", "45.03.01"],

    "Образование (Учитель)|История": ["44.03.05", "46.03.01"],
    "Образование (Учитель)|Математика": ["44.03.05", "01.03.01"],
    "Образование (Учитель)|Начальные классы": ["44.03.05", "44.03.01"],
    "Образование (Учитель)|Иностранные языки": ["44.03.05", "45.03.02"],
    "Образование (Учитель)|Русский язык и литература": ["44.03.05", "45.03.01"],
    "Образование (Учитель)|Информатика и ИКТ": ["44.03.05", "09.03.01"],
    "Образование (Учитель)|Физическая культура": ["49.03.01", "44.03.05"],
    "Образование (Учитель)|Педагогика и психология": ["44.03.02", "44.03.05"],
    "Образование (Учитель)|Не уверен(а)": ["44.03.05", "44.03.01"],
}


ZAPASNYE_NAPRAVLENIYA = {
    "IT и Программирование": ["09.03.01", "09.03.02", "09.03.03", "09.03.04", "01.03.02", "02.03.03"],
    "Медицина (Врач)": ["31.05.01", "31.05.02", "31.05.03", "33.05.01"],
    "Инженерия и Техника": ["15.03.01", "13.03.02", "08.03.01", "15.03.04"],
    "Экономика и Бизнес": ["38.03.01", "38.03.02", "38.03.05"],
    "Гуманитарные науки": ["40.03.01", "37.03.01", "45.03.01", "45.03.02", "46.03.01"],
    "Образование (Учитель)": ["44.03.05", "44.03.01", "44.03.02"],
}


TEMA_SFERY = {
    "IT и Программирование": "IT",
    "Медицина (Врач)": "МЕДИЦИНА",
    "Инженерия и Техника": "ИНЖЕНЕРИЯ",
    "Экономика и Бизнес": "ЭКОНОМИКА",
    "Гуманитарные науки": "ГУМАНИТАРНЫЕ",
    "Образование (Учитель)": "ПЕДАГОГИКА",
}


KLYUCHEVYE_SLOVA = [
    (["сайт", "программ", "код", "компьют", "информ", "игр", "данн", "хак"], "IT и Программирование"),
    (["врач", "медиц", "леч", "зубн", "лекарств", "препарат"], "Медицина (Врач)"),
    (["инженер", "стро", "машин", "робот", "энер", "электр", "техник", "механ"], "Инженерия и Техника"),
    (["эконом", "бизнес", "финанс", "деньг", "маркет", "бухг", "банк"], "Экономика и Бизнес"),
    (["язык", "юрист", "прав", "психолог", "истори", "журнал", "филолог"], "Гуманитарные науки"),
    (["учител", "преподав", "школ", "дет", "педаг"], "Образование (Учитель)"),
]


GORODA_REGION = {
    "казань": "татарстан",
    "екатеринбург": "свердловск",
    "екб": "свердловск",
    "нижний новгород": "нижегородск",
    "нн": "нижегородск",
    "самара": "самарская",
    "уфа": "башкортостан",
    "краснодар": "краснодарский",
    "ростов": "ростовская",
    "воронеж": "воронежская",
    "волгоград": "волгоградская",
    "омск": "омская",
    "челябинск": "челябинская",
    "пермь": "пермский",
    "красноярск": "красноярский",
    "владивосток": "приморский",
    "иркутск": "иркутская",
    "саратов": "саратовская",
    "тюмень": "тюменская",
    "брянск": "брянская",
    "тула": "тульская",
    "симферополь": "крым",
    "ялта": "крым",
}


GORODA_ALIAS = {
    "питер": "санкт-петербург",
    "спб": "санкт-петербург",
    "санкт": "санкт-петербург",
    "мск": "москва",
}


def slova_gorodov(user_goroda):
    if not user_goroda:
        return None
    text = user_goroda.lower()
    if "люб" in text:
        return None
    slova = [s.strip(" ,.") for s in text.replace(",", " ").split() if s.strip(" ,.")]
    return slova or None


def gorod_podhodyit(v, slova):
    gde = (v["gorod"] + " " + v["region"]).lower()
    for s in slova:
        if s in GORODA_ALIAS:
            s = GORODA_ALIAS[s]
        if s in gde:
            return True

        if s in GORODA_REGION and GORODA_REGION[s] in gde:
            return True
    return False


class UserRequest(BaseModel):
    career_broad: str
    career_specific: str
    open_answers: str
    subjects_scores: dict
    total_score: int
    dorm: bool
    tuition: str
    max_budget: int
    cities: str
    extra_wishes: str


class ReviewRequest(BaseModel):
    university_name: str
    specialty_name: str



POZITIVNYE_FRAZY = [
    "отличные преподаватели", "опытные преподаватели", "добрые преподаватели",
    "сильная подготовка", "крепкие знания", "хорошее образование",
    "много практики", "интересная учеба", "дружный коллектив",
    "хорошее общежитие", "чистое общежитие", "вкусная еда в столовой",
    "много бюджетных мест", "достойная стипендия", "хорошие лаборатории",
    "современное оборудование", "насыщенная студенческая жизнь",
    "много кружков и секций", "отличная библиотека", "удобное расписание",
    "легко найти работу после выпуска", "выпускников охотно берут",
    "престижный диплом", "сильный вуз", "красивый кампус",
    "хорошая репутация", "понятные лекции", "помогают с практикой",
    "есть военная кафедра", "бесплатные курсы", "много олимпиад и конкурсов",
    "активный студсовет", "спортивные секции", "дешевая столовая",
    "хорошее расположение", "просторные аудитории", "интересные предметы",
    "преподаватели объясняют понятно", "много стажировок",
]

NEGATIVNYE_FRAZY = [
    "высокая стоимость обучения", "дорогая учеба", "мало бюджетных мест",
    "грязное общежитие", "далеко от метро", "строгие преподаватели",
    "жесткие преподаватели", "постоянные перегрузки", "перегруженная программа",
    "много бесполезных предметов", "старое оборудование", "ветхие корпуса",
    "скучные лекции", "непонятные лекции", "плохая организация учебы",
    "бюрократия", "очереди в деканат", "трудно закрывать сессию",
    "много отчислений", "высокий конкурс", "не дают общежитие",
    "дорогое общежитие", "плохая столовая", "мало практики",
    "устаревшая программа", "преподавателям наплевать на студентов",
    "токсичный коллектив", "унизительное отношение", "кричат на студентов",
    "завышенные требования", "слабый вуз", "низкое качество обучения",
    "плохая репутация", "тяжело найти работу", "далекое расположение",
    "холодные аудитории", "толпы студентов в коридорах",
    "не хватает мест в библиотеке", "нет нормальных лабораторий",
]


class NaivnuyBayes:
    def __init__(self):
        self.slova = {}
        self.itogi = [0, 0]

    def obuchit(self, text, polozhitelniy):
        i = 1 if polozhitelniy else 0
        self.itogi[i] += 1
        for slovo in self._slova(text):
            if slovo not in self.slova:
                self.slova[slovo] = [0, 0]
            self.slova[slovo][i] += 1

    def veroyatnost_pologitelnogo(self, text):
        neg, poz = self.itogi
        vsego = neg + poz
        if vsego == 0:
            return 0.5
        shans_poz = 1.0
        shans_neg = 1.0
        for slovo in self._slova(text):
            n_i, p_i = self.slova.get(slovo, [0, 0])
            shans_poz = shans_poz * (p_i + 1) / (poz + 2)
            shans_neg = shans_neg * (n_i + 1) / (neg + 2)

        chisl_poz = (poz + 1) / (vsego + 2) * shans_poz
        chisl_neg = (neg + 1) / (vsego + 2) * shans_neg
        if chisl_poz + chisl_neg == 0:
            return 0.5
        return chisl_poz / (chisl_poz + chisl_neg)

    def _slova(self, text):
        return re.findall(r"[а-яёa-z]+", text.lower())


bayes = NaivnuyBayes()


@app.on_event("startup")
def zapusk():
    llm.train("corpus.txt")
    for fraza in POZITIVNYE_FRAZY:
        bayes.obuchit(fraza, True)
    for fraza in NEGATIVNYE_FRAZY:
        bayes.obuchit(fraza, False)
    vuzy = vse_vuzy()
    if not vuzy:
        print("ВАЖНО: база vuzi.db пустая, соберите ее скриптом sozdanie_bazi.py")
    else:
        print("Сервер запустился, в базе", len(vuzy), "вузов")



def shansi(diff):
    if diff >= 5:
        return "Высокий"
    if diff >= -10:
        return "Средний"
    return "Низкий"


def top3_balla(subjects_scores):
    ball = list(subjects_scores.values())
    ball.sort(reverse=True)
    return sum(ball[:3])


def ekzameny_podhodyat(prog, user_subjects):
    nuzhny = set()
    for e in prog["ekzameny"]:
        k = EGE_KLYUCHI.get(e.lower())
        if k:
            nuzhny.add(k)
    if not nuzhny.issubset(user_subjects):
        return False

    vybor = []
    for e in prog["vybor"]:
        k = EGE_KLYUCHI.get(e.lower())
        if k:
            vybor.append(k)
    if vybor and not any(k in user_subjects for k in vybor):
        return False
    return True


def opredeli_sfery(req):
    sf = req.career_broad
    prof = req.career_specific
    if "Не уверен" in prof and req.open_answers:
        text = req.open_answers.lower()
        for slova, sf in KLYUCHEVYE_SLOVA:
            if any(s in text for s in slova):
                break
    if sf not in ZAPASNYE_NAPRAVLENIYA:
        sf = "IT и Программирование"

    kody = NAPRAVLENIYA.get(sf + "|" + req.career_specific)
    if not kody:
        kody = NAPRAVLENIYA.get(sf + "|Не уверен(а)")
    if not kody:
        kody = ["09.03.01"]
    return sf, kody


def podbor_vuzov(req):
    sf, kody = opredeli_sfery(req)
    tema = TEMA_SFERY.get(sf)

    user_subjects = set(req.subjects_scores.keys())
    top3 = top3_balla(req.subjects_scores)

    vuzy = vse_vuzy()

    vse_program = programmy_po_kodam(kody)

    vuz_progs = {}
    for p in vse_program:
        spis = vuz_progs.setdefault(p["vuz_id"], [])
        if p["forma"] and "очно" not in p["forma"]:
            continue
        if any(x["kod"] == p["kod"] and x["profil"] == p["profil"] for x in spis):
            continue
        spis.append(p)

    kandidat = []
    for vuz_id, progs in vuz_progs.items():
        v = vuzy.get(vuz_id)
        if not progs or not v:
            continue
        kandidat.append({"v": v, "progs": progs})


    for k in kandidat:
        podhodyat = []
        for p in k["progs"]:
            if not ekzameny_podhodyat(p, user_subjects):
                continue
            podhodyat.append(p)
        if not podhodyat:
            podhodyat = k["progs"]

        podhodyat.sort(key=lambda p: (p["ball"] == 0, abs(top3 - p["ball"])))
        k["progs"] = podhodyat[:3]


    vuzy_v_gorode = None
    slova = slova_gorodov(req.cities)
    if slova:
        podhodyat = set(v["id"] for v in vuzy.values() if gorod_podhodyit(v, slova))
        if podhodyat:
            vuzy_v_gorode = podhodyat
            po_gorodu = [k for k in kandidat if k["v"]["id"] in vuzy_v_gorode]
            if len(po_gorodu) >= 5:
                kandidat = po_gorodu
            else:

                print("По городу нашлось только", len(po_gorodu), "вузов")
        else:
            print("Такого города нет в базе, покажу вузы из любых городов")

    for k in kandidat:
        luchsh = k["progs"][0]
        och = k["v"]["reyting"]
        if vuzy_v_gorode is None or k["v"]["id"] in vuzy_v_gorode:
            och += 3
        if luchsh["ball"] and shansi(top3 - luchsh["ball"]) != "Низкий":
            och += 3
        if luchsh["ball"]:
            och -= min(3, abs(top3 - luchsh["ball"]) / 10.0)
        if req.max_budget and k["v"]["cena"] and k["v"]["cena"] <= req.max_budget:
            och += 1
        k["ochki"] = och

    kandidat.sort(key=lambda k: -k["ochki"])
    kandidat = kandidat[:8]


    for k in kandidat:
        if req.dorm and k["v"]["obsh"]:
            k["ochki"] += 2

    kandidat.sort(key=lambda k: -k["ochki"])
    luchshie = kandidat[:5]


    nado_dobrat = [k for k in luchshie if len(k["progs"]) < 3]
    if nado_dobrat:
        zapas_progs = programmy_po_kodam(ZAPASNYE_NAPRAVLENIYA[sf])
        for k in nado_dobrat:
            for p in zapas_progs:
                if len(k["progs"]) >= 3:
                    break
                if p["vuz_id"] != k["v"]["id"]:
                    continue
                if p["forma"] and "очно" not in p["forma"]:
                    continue
                if not ekzameny_podhodyat(p, user_subjects):
                    continue
                if any(x["kod"] == p["kod"] and x["profil"] == p["profil"] for x in k["progs"]):
                    continue
                k["progs"].append(p)

    universitet = []
    for k in luchshie:
        v = k["v"]

        opisanie = v["imya"] + " — вуз в регионе «" + v["region"] + "»."
        if v["reyting"]:
            opisanie += " Рейтинг " + str(v["reyting"]) + " из 10 по отзывам студентов."
        opisanie += " " + llm.generate(v["kratko"], tema="ОБЩЕЕ", n_predlozheniy=2)

        program = []
        for p in k["progs"][:3]:
            ball = p["ball"]

            if p["bvi"]:
                shans_budget = "Низкий"
                shans_platnoe = "Низкий"
                obyasn = "На программу поступают только олимпиадники (БВИ)."
            elif ball == 0:
                shans_budget = "Средний"
                shans_platnoe = "Высокий"
                obyasn = "Проходной балл по программе не нашелся, шансы оценил примерно."
            else:

                shans_budget = shansi(top3 - ball)
                shans_platnoe = shansi(top3 - (ball - 15))
                obyasn = ("Ваш балл по трем предметам " + str(top3) +
                          ", проходной на бюджет в 2025 году был " + str(ball) +
                          ", на платное обычно ниже.")

            opis_prog = "Направление «" + p["kod"] + " " + p["nazvanie"] + "», " + p["uroven"] + "."
            profil = p["profil"]
            if len(profil) > 90:
                profil = profil[:90] + "..."
            if profil:
                opis_prog += " Профиль: " + profil + "."
            ekz = p["ekzameny"] + ([" или ".join(p["vybor"])] if p["vybor"] else [])
            if ekz:
                opis_prog += " ЕГЭ для поступления: " + ", ".join(ekz) + "."
            opis_prog += " " + llm.generate(p["nazvanie"], tema, n_predlozheniy=1)

            program.append({
                "specialty_name": p["kod"] + " " + p["nazvanie"],
                "specialty_description": opis_prog,
                "chance_budget": shans_budget,
                "chance_paid": shans_platnoe,
                "explanation": obyasn,
                "paid_tuition_price": v["cena"],
            })

        universitet.append({
            "name": v["kratko"],
            "uni_description": opisanie,
            "dormitory_available": v["obsh"],
            "official_website_link": v["sait"],
            "programs": program,
        })

    return universitet


@app.post("/api/generate-recommendations")
def generate_recommendations(req: UserRequest):
    try:
        universitet = podbor_vuzov(req)
    except Exception as e:
        print("Ошибка подбора:", e)
        return {"error": True, "message": "Не удалось подобрать вузы (проблема с базой данных). Попробуйте позже."}

    if not universitet:
        return {"error": True,
                "message": "По вашему запросу ничего не нашлось. Попробуйте другую специальность или предметы ЕГЭ."}

    session_id = str(uuid.uuid4())
    cache[session_id] = {
        "total_score": req.total_score,
        "career_broad": req.career_broad,
        "career_specific": req.career_specific,
        "tuition": req.tuition,
        "dorm": req.dorm,
        "universities": universitet,
    }
    return {"session_id": session_id}


@app.get("/api/get-session/{session_id}")
def get_session(session_id: str):
    if session_id in cache:
        return cache[session_id]
    raise HTTPException(status_code=404, detail="Session not found")


@app.post("/api/summarize-reviews")
def summarize_reviews(req: ReviewRequest):
    def sokratit(t):
        t = t.strip()
        if len(t) > 130:
            t = t[:130].rsplit(" ", 1)[0] + "…"
        return t

    try:
        v = vuz_po_imeni(req.university_name)
        if not v:
            return {"summary": "Не нашел такой вуз в базе. Попробуйте позже."}

        plusy, minusy = otzyvy_vuza(v["id"])
        if not plusy and not minusy:
            return {"summary": "Отзывов по этому вузу пока нет."}

        plusy.sort(key=lambda t: -bayes.veroyatnost_pologitelnogo(t))
        minusy.sort(key=lambda t: bayes.veroyatnost_pologitelnogo(t))

        text = "Преимущества университета:\n"
        for p in plusy[:3]:
            text += "- " + sokratit(p) + "\n"
        text += "\nНедостатки университета:\n"
        for m in minusy[:3]:
            text += "- " + sokratit(m) + "\n"
        return {"summary": text}
    except Exception as e:
        print("Ошибка суммаризации:", e)
        return {"summary": "Не удалось загрузить отзывы. Попробуйте позже."}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)
