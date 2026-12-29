"""Fælles regler for varer uden egne mærkater: alkohol, kategori, og hvad der ikke er mad."""
import collections, math, re


def samlet(t):
    """Et langt mønster delt over flere linjer. Mellemrum i mønstret tæller med."""
    return re.compile("".join(l.strip() for l in t.splitlines()), re.I)


KATEGORIER = {  # Kildernes egne navne -> sidens otte kategorier
    "broed-og-kager": "Brød & kager", "Brød & Bavinchi": "Brød & kager", "drikkevarer": "Drikkevarer", "frost": "Frost", "frugt-og-groent": "Frugt & grønt",
    "kolonial": "Kolonial", "mad-fra-hele-verden": "Kolonial", "koed-og-fisk": "Kød & fisk", "Kød, fisk & fjerkræ": "Kød & fisk",
    "mejeri-og-koel": "Mejeri & køl", "Mejeri": "Mejeri & køl", "Ost m.v.": "Mejeri & køl", "Køl": "Mejeri & køl", "Nemt & hurtigt": "Mejeri & køl",
    "slik-og-snacks": "Slik & snacks", "Slik": "Slik & snacks"}
# Enkelte varer står i en forkert kategori hos kilden.
FLYTTES = [("Kød & fisk", re.compile(r"burger ?boost", re.I)), ("Drikkevarer", re.compile(r"robby bubble", re.I))]
IKKE_VIN = re.compile(r"mælk|fløde|kefir|yoghurt|skyr|cultura|a38|ymer|fraiche|\w*is\b|dressing|sauce|suppe", re.I)


def ret_kategori(navn, kategori, enhed=None, maengde=None):
    """Kategorien, som den burde være. En flaske vin under slik ville ellers mangle sin aldersgrænse."""
    if kategori in ("Slik & snacks", "Mejeri & køl") and enhed == "ml" and maengde in (700, 750) and not IKKE_VIN.search(navn):
        return "Drikkevarer"
    return next((k for k, ord_ in FLYTTES if ord_.search(navn)), kategori)


# Drikkevarer regnes som alkohol, medmindre navnet siger andet. Vinnavne er der uendeligt mange af, sodavand og juice er til at tælle.
UDEN = re.compile(r"alkohol\s?fri|uden alkohol|non.?al|alcohol.?free|\bfree\b|\bnozeco\b|\bish\b|(?<![\d,.])0(?:[,.][0-5])?\s?%|\b0[,.]0\b|\bzero\b(?!.*(?:gin|vodka))", re.I)
BLOED = samlet(r"""\b(?:coca|cola|pepsi|faxe kondi|fanta|sprite|fuze|mirinda|seven.?up|7.?up|schweppes|tonic|ginger (?:beer|ale)|sodavand|soda|squash|dr\.? pepper|lemonade|limonade|\w*brus|isotonic|powerade|gatorade|sports?(?:vand|drik|brus)|topform|state|nåbe|aloe vera|blue keld|ego|
    san pellegrino|pellegrino|citronvand|danskvand|vand|kildevand|mineralvand|aqua|\w*most|hyldeblomst\w*|naturig|naturlig|naturfrisk|holmene|bland selv|tranebær|solbær|oat|havre(?:drik|mælk)|barista|\w*filtre|nul sukker|sukkerfri|ramlösa|egekilde|evian|perrier (?:vand|mineral\w*|lemon|lime|citron)|vitamin|capri.?sun|fun light|mountain dew|noda|nornir|scoop|suk\.fri|pulverblanding|valsølille|tørst|ribena|iced? ?tea|iste|kombucha|kokosvand|
    \w*juice|juicy|smoothie|\w*nektar|\w*saft|saftevand|rynkeby|innocent|god morgen|froosh|cocio|kakao\w*|chokolademælk|\w*mælk|\w*drik|happy zoo|skyr|yoghurt|\w*protein\w*|electrolyt\w*|hydro ?tabs|high5|bodylab|purepower|murph|optimum nutrition|
    red bull|monster|booster|cult energy|nocco|celsius|burn|energy|energi\w*|elektrolyt\w*|iskaffe|starbucks|
    kaffe\w*|coffee|espresso|cappuccino|latte|lungo|ristretto|caff[eè]|kapsler|\w*bønner|te|urtete|skovbærte|kamillete|rooibos|tebreve|tea|earl grey|chai|brevete|urtete|nescafé|nescafe|merrild|gevalia|lavazza|l.or|peter larsen|illy|bki|karat|tassimo|senseo|pickwick|lipton|twinings|dolce gusto|nespresso|café noir|
    shake.?it|master of mixes|\w*mixe?r|mikser|\w*sirup|syrup|grenadine|fever.?tree|birdcage|monin|lime ?juice|margarita mixer|børne\w*|robby bubble|paw patrol|unicorn|peppa pig|smurf\w*|party drin?k|mocktail|isterninger)\b""")
SIKKER = re.compile(r"squash|sodavand|sportsvand|smoothie|\bjuice|ginger (?:beer|ale)|fever.?tree|schweppes|god ?morgen|innocent|ingefær.?shot", re.I)
SPIRITUS = re.compile(r"vodka|\bgin\b|\bro?u?m\b|whisk|jack daniel|\d ?% ?vol", re.I)
STAERK = samlet(r"""(?:\bvodka|\bgin\b|\brom\b|\brum\b|whisk|bourbon|cognac|brandy|tequila|lik[øo]r|liqueur|liqour|snaps|akvavit|aquavit|bitter\b|\bshots?\b|pilsner|\bbeer\b(?! \w*ginger)|\w+bryg\b|\bøl\b|\bale\b|\bipa\b|lager|stout|\bporter\b|weiss|
    \bvin\b|rødvin|hvidvin|rosévin|portvin|champagne|cava\b|prosecco|cr[ée]mant|spumante|merlot|cabernet|chardonnay|riesling|sauvignon|pinot|shiraz|syrah|malbec|zinfandel|ripasso|amarone|barolo|chablis|rioja|moscato|
    cider|breezer|somersby|shaker|smirnoff|bacardi|baileys|jägermeister|aperol|campari|fernet|gammel dansk|\bmokaï|absolut\b|jack daniel|captain morgan|malibu|kahl[uú]a|tuborg|carlsberg|heineken|corona\b|grimbergen|1664|kronenbourg|royal (?:pilsner|export)|hoegaarden|leffe)""")
PROCENT = re.compile(r"(?<![\d,.])(\d{1,2}(?:[.,]\d)?)\s?%")


def alkohol(navn, kategori, info=""):
    """Har varen aldersgrænse?"""
    alt = navn + " " + info
    if kategori != "Drikkevarer" or UDEN.search(alt) or SIKKER.search(alt) and not SPIRITUS.search(navn):
        return False
    procent = [float(p.replace(",", ".")) for p in PROCENT.findall(navn)]
    if any(1.2 <= p <= 80 for p in procent) and not re.search(r"juice|saft|mælk|kakao", navn, re.I):
        return True
    if STAERK.search(navn):
        return True
    return not BLOED.search(alt)


IKKE_MAD = samlet(r"""[a-zæøå]{3,}lys\b|serpentin|rysler|konfetti|bordbombe|knallert|knaldperle|nytårspynt|serviet|toilet\w*|køkkenrulle|(?<!ris)papir\b|opvask|\bvask\b|(?<!søde)middel\b|skylle|bleer|til (?:hund|kat)|dogman|kattemad|hundemad|
    tørfoder|vådfoder|tørkost|menuboks|(?:hunde|katte)snack|whiskas|frolic|pedigree|dreamies|sheba|cesar\b|purina|gourmet (?:perle|gold)|\blatz\b|adventuros|\biams\b|best friend|royal canin|kattegrus|
    ajax|klorin|harpic|neophos|rodalon|vanish|\bomo\b|bamseline|fairy|\bvel\b|beckmann|rengøring|affaldspose|personlig pleje|shampoo|balsam\b(?!ico)|sæbe|tand(?:pasta|børste)|deo\b|deodorant|serum|liquid cream|revitalift|
    \b(?:edt|edp)\b|\beau de\b|parfume|\bdufte?\b|(?:hud|krops|hår)pleje|lotion|\bhår(?:voks|spray|kur|farve|\b)|make-?up|mascara|øjenskygge|cleanser|micellar|scalp|shower|(?:dag|nat|hånd|ansigts|sol)creme|ansigts\w*|barber(?:skum|blad|gel)|
    livol|vitaminer/|kosttilskud|kreatin|magnesium|baldrian|asonor|biotherm|lanc[oô]me|armani|paco rabanne|calvin klein|hugo boss|davidoff|beckham|ralph lauren|carolina herrera|la roche|cerave|apoderma|nizocare|maybelline|l.or[eé]al|(?<!marie )garnier|nivea|labello|\btaft\b|medicube|cosrx|clin(?:i)?que|av[eèé]ne|collagen|hydrogel|\bid hair|biodance|
    champagneglas|\bglas\b(?= \d)|fyrværkeri|batteri|\w*maskine\b|libero|pampers|bind\b|tamponer|\bgryde\b|\b(?:stege|saute|wok)?pande\b|håndklæde|sengetøj|strømper|legetøj|blomster\b(?! ?honning)|buket\b|neglelak|lakfjerner|glattejern|drikkeflaske|tulipaner|orkidé|plante\b""")


def stammer(t):
    return {o[:6] for o in re.findall(r"[a-zæøåéüöä]{3,}", t.lower())}


# Ord, der afgør kategorien alene. Bruges før gættet.
SIKRE_ORD = [("Frost", r"\bis(?:kasse|pinde|bæger|kage)?\b"), ("Kød & fisk", r"steaks?\b|bøf(?:fer)?\b|medaljon|entrecote|rib.?eye|mørbrad|culotte|cuvette|okseklump"),
             ("Kolonial", r"pasta\b|(?:hakkede|flåede)\b.*tomat|grød\b"), ("Frugt & grønt", r"litchi|mango\b|ananas\b")]


class Gaet:
    """Gætter kategorien ud fra ordene i varer, hvor kategorien allerede er kendt (naiv Bayes)."""

    def __init__(self, kendte):
        self.ord, self.antal = collections.defaultdict(collections.Counter), collections.Counter()
        for navn, kat in kendte:
            self.antal[kat] += 1
            for o in self.traek(navn):
                self.ord[o][kat] += 1

    @staticmethod
    def traek(navn):
        """Ordets begyndelse og slutning. På dansk står det vigtigste sidst: skæreOST, hamburgerRYG."""
        return {t for o in re.findall(r"[a-zæøåéüöä]{3,}", navn.lower()) for t in (o[:6], "^" + o[:4], o[-4:] + "$")}

    def __call__(self, navn, ikke=()):
        for kat, ord_ in SIKRE_ORD:
            if re.search(ord_, navn, re.I):
                return kat
        point = {k: 0.3 * math.log(n) for k, n in self.antal.items() if k not in ikke}
        for o in self.traek(navn):
            if o in self.ord:
                for k in point:
                    point[k] += math.log(self.ord[o][k] / self.antal[k] + 0.002)
        return max(point, key=point.get)
