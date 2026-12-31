import fs from 'node:fs';
import path from 'node:path';

const ROOT = process.cwd();
const LISTINGS_PATH = path.join(ROOT, 'data', 'listings.json');
const RSS_CACHE_PATH = path.join(ROOT, 'data', 'pinterest_rss_cache.json');

const EXCLUSION_RE = /\b(?:sean(?:\s+john)?|akademiks|baby[\s_-]*me)\b/i; const OPAQUE_BUNDLE_RE = /\b(?:mystery|blind|surprise|random|assorted|unknown|unrevealed|grab[\s-]?bags?)\b/i;

function norm(value) {
  return String(value || '')
    .normalize('NFKD')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, ' ')
    .trim();
}

function isExcludedText(value) {
  return EXCLUSION_RE.test(String(value || '').replace(/\+/g, ' ').replace(/%20/gi, ' '));
}

function isExcludedListing(listing) {
  if (!listing || typeof listing !== 'object') return false;
  return ((t) => isExcludedText(t) || OPAQUE_BUNDLE_RE.test(t))([
    listing.title,
    listing.name,
    listing.description,
    listing.brand,
    listing.maker,
    listing.manufacturer,
  ].filter(Boolean).join(' '));
}

function isExcludedReference(pin) {
  if (!pin || typeof pin !== 'object') return false;
  return isExcludedText([pin.title, pin.section, pin.board, pin.src, pin.url].filter(Boolean).join(' '));
}

const COMPOUNDS = [
  [/\bshoulder ?bags?\b/g, 'shoulder bag'],
  [/\bcross ?bod(?:y|ies)\b/g, 'crossbody'],
  [/\btrench ?coats?\b/g, 'trench coat'],
  [/\bpuffer ?coats?\b/g, 'puffer coat'],
  [/\bfur ?trim\b/g, 'fur trim'],
  [/\bfur ?lined\b/g, 'fur lined'],
  [/\bmink ?fur\b/g, 'mink fur'],
  [/\bsimeshearling\b/g, 'shearling'],
  [/\bgrandpa ?(?:sweater|swaeter)s?\b/g, 'grandpa sweater'],
  [/\b(?:sweater|swaeter)s?\b/g, 'sweater'],
  [/\bleather ?j(?:e)?ackets?\b/g, 'leather jacket'],
  [/\bj(?:e)?ackets?\b/g, 'jacket'],
  [/\bwork ?shoes?\b/g, 'work shoe'],
  [/\bten(?:n)?is ?shoes?\b/g, 'sneaker'],
  [/\bankle ?boots?\b/g, 'ankle boot'],
  [/\bheeled ?boots?\b/g, 'heeled boot'],
  [/\bcalf ?high\b/g, 'calf high'],
  [/\bknee ?high\b/g, 'knee high'],
  [/\bkitten ?heels?\b/g, 'kitten heel'],
  [/\bstilettos?\b/g, 'stiletto heel'],
  [/\bslingbacks?\b/g, 'slingback heel'],
  [/\bmary ?janes?\b/g, 'mary jane'],
  [/\bsquare ?toe\b/g, 'square toe'],
  [/\bpointed ?toe\b/g, 'pointed toe'],
  [/\bround ?toe\b/g, 'round toe'],
  [/\bclose ?toe\b/g, 'closed toe'],
  [/\bscupltural ?heel\b/g, 'sculptural heel'],
  [/\bcontrast ?stich(?:ing)?\b/g, 'contrast stitch'],
  [/\blogo ?lock\b/g, 'logo lock'],
  [/\bfront ?pockets?\b/g, 'front pockets'],
  [/\bred ?detailing\b/g, 'red'],
  [/\bdark ?brown\b/g, 'dark brown'],
  [/\bchocolate ?brown\b|\bchoclate\b/g, 'chocolate brown'],
  [/\brich ?brown\b/g, 'rich brown'],
  [/\bdark ?green\b/g, 'dark green'],
  [/\bdark ?red\b/g, 'dark red'],
  [/\bblack ?brown\b/g, 'black brown'],
  [/\bblack ?grey\b|\bblack ?gray\b/g, 'black gray'],
  [/\bblack ?white\b/g, 'black white'],
  [/\bred ?and ?black\b/g, 'red black'],
  [/\bgarcia ?purple\b/g, 'purple'],
  [/\bpaten ?leather\b|\bpatent ?leather\b/g, 'patent leather'],
  [/\bpebble(?:d)? ?leather\b/g, 'pebbled leather'],
  [/\bcroc ?leather\b/g, 'croc embossed leather'],
  [/\bebossed ?leather\b|\bembossed ?leather\b/g, 'embossed leather'],
  [/\bcouderoy\b/g, 'corduroy'],
  [/\bburgandy\b/g, 'burgundy'],
  [/\bmitliary ?cut\b|\bmilitary ?cut\b/g, 'military cut'],
  [/\bmiltary ?buckles?\b/g, 'military buckle'],
  [/\bprincess ?cut\b/g, 'princess cut'],
  [/\ba ?line\b/g, 'a line'],
  [/\bbell ?sleves?\b/g, 'bell sleeve'],
  [/\bhigh ?neck\b/g, 'high neck'],
  [/\bv ?neck\b/g, 'v neck'],
  [/\bzip ?up\b/g, 'zip up'],
  [/\bbutton ?front\b/g, 'button front'],
  [/\bchunky ?knit\b/g, 'chunky knit'],
  [/\bpirced\b/g, 'pierced'],
  [/\bvitage\b/g, 'vintage'],
  [/\bleater\b/g, 'leather'],
  [/\btruereligon\b/g, 'true religion'],
  [/\bedhardy\b/g, 'ed hardy'],
  [/\bsketchers\b|\bscketchers\b/g, 'skechers'],
  [/\bnewbalence\b/g, 'new balance'],
  [/\bgwenstifani\b/g, 'gwen stefani'],
  [/\bmalboroclassics\b/g, 'marlboro classics'],
  [/\bcolebauton\b/g, 'cole bauton'],
  [/\bblastersclub\b/g, 'blasters club'],
  [/\betienneaigner\b/g, 'etienne aigner'],
  [/\btoryburch\b/g, 'tory burch'],
  [/\bmiumiu\b/g, 'miu miu'],
  [/\bnoboundaries\b/g, 'no boundaries'],
  [/\bterrylewis\b/g, 'terry lewis'],
  [/\bettro\b/g, 'etro'],
  [/\blinseyhampton\b/g, 'lindsay hampton'],
  [/\btaylormasterpiece\b/g, 'taylor masterpiece'],
  [/\bwide ?foot\b/g, 'wide fit'],
  [/\bwristlets?\b/g, 'handbag'],
  [/\bcartera\b/g, 'handbag'],
  [/\bpatgtern\b/g, 'patterned'],
  [/\bhorse ?bit\b/g, 'horsebit'],
  [/\bbuckle ?closures?\b/g, 'buckle'],
];

function splitAndClean(text) {
  let out = String(text || '')
    .replace(/([a-z0-9])([A-Z])/g, '$1 $2')
    .replace(/[_/\\\-]+/g, ' ')
    .replace(/\.[a-z0-9]{2,4}\b/gi, ' ');
  out = norm(out);
  for (const [re, replacement] of COMPOUNDS) {
    out = out.replace(re, replacement);
  }
  return out.replace(/\s+/g, ' ').trim();
}

function urlSlugText(url) {
  if (!url || typeof url !== 'string') return '';
  try {
    const parsed = new URL(url);
    const parts = decodeURIComponent(parsed.pathname).split('/').filter(Boolean);
    const slug = parts[parts.length - 1] || '';
    if (slug && !/^\d+$/.test(slug)) {
      return splitAndClean(slug);
    }
  } catch {
    return '';
  }
  return '';
}

function prettifyFilenameFromSrc(src) {
  if (!src || typeof src !== 'string' || !/^Pins\//i.test(src)) return '';
  try {
    const decoded = decodeURIComponent(src);
    const base = decoded.split('/').pop() || '';
    return base.replace(/\.[a-z0-9]{2,4}$/i, '').replace(/[_-]+/g, ' ').trim();
  } catch {
    return '';
  }
}

function recordText(record, { includeUrl = true, includeArchetype = false } = {}) {
  if (typeof record === 'string') return splitAndClean(record);
  if (!record || typeof record !== 'object') return '';
  const fields = [];
  for (const k of [
    'title', 'description', 'category', 'subcategory', 'name', 'type', 'brand',
    'color', 'colour', 'material', 'fabric', 'upper_material', 'model', 'model_name',
  ]) {
    if (record[k]) fields.push(String(record[k]));
  }
  const aspects = record.item_aspects || record.localizedAspects;
  if (aspects && typeof aspects === 'object') {
    if (Array.isArray(aspects)) {
      for (const a of aspects) {
        if (a && typeof a === 'object') {
          fields.push(`${a.name || ''} ${a.value || ''}`);
        }
      }
    } else {
      for (const [k, v] of Object.entries(aspects)) {
        fields.push(`${k} ${v}`);
      }
    }
  }
  if (includeUrl && record.url) fields.push(urlSlugText(record.url));
  if (includeArchetype && Array.isArray(record.pinArchetypeMatches) && record.pinArchetypeMatches[0]) {
    const a = record.pinArchetypeMatches[0];
    if (a.descriptor) fields.push(String(a.descriptor));
    if (a.label) fields.push(String(a.label));
  }
  return splitAndClean(fields.join(' '));
}

const TYPE_RULES = [
  ['handbag', /\b(handbag|purse|pocketbook|satchel|tote|clutch|bag|bags|shoulder bag|crossbody|hobo|baguette|ergo|wallet|wristlet)\b/],
  ['shoe', /\b(shoe|shoes|footwear|boot|boots|heel|heels|sneaker|sneakers|loafer|loafers|mule|mules|sandal|sandals|mary jane|pump|pumps|flat|flats|wedge|wedges|stiletto|slingback|jammers)\b/],
  ['jewelry', /\b(jewelry|jewellery|necklace|bracelet|ring|earring|brooch|pendant)\b/],
  ['outerwear', /\b(coat|trench|pea coat|penny coat|overcoat|jacket|bomber|moto|aviator|windbreaker|parka|blazer|sport coat|puffer|ponchos?|vests?|robes?|duster|cardigan coat)\b/],
  ['knitwear', /\b(cardigan|sweater|jumper|knitwear|grandpa sweater|pullovers?|mohair|boucle|knit top)\b/],
  ['hoodie', /\b(hoodie|sweatshirt|zip up)\b/],
  ['dress', /\b(shirt dress|shirtdress|gown)\b|\bdress\b(?!\s+shirt)/],
  ['shirt', /\b(dress shirt|t shirt|tee|shirt|blouse|top|button down|button front|polo|tank top|tank|rugby shirt)\b/],
  ['pants', /\b(pants|trousers|jeans|slacks|leggings|shorts|cargo)\b/],
  ['skirt', /\b(skirt|petticoats?)\b/],
  ['suit', /\bsuits?\b/],
  ['jumpsuit', /\b(jumpsuit|playsuit|romper|coveralls?)\b/],
  ['scarf', /\b(scarf|scarves|shawl)\b/],
  ['belt', /\b(belt|belts)\b/],
  ['hat', /\b(hat|hats|cap|beanie)\b/],
];

const SECTION_TYPES = {
  'bags baby': 'handbag',
  'twinkle toes': 'shoe',
  'on top': 'outerwear',
  'bottom bitches': 'pants',
};

const APPAREL_TYPES = new Set([
  'outerwear', 'knitwear', 'hoodie', 'dress', 'shirt', 'pants', 'skirt', 'suit', 'jumpsuit',
]);

function typeWithSource(record, isPin = false) {
  let text = recordText(record, { includeUrl: !isPin, includeArchetype: false });
  text = text.replace(/\bo ring\b|\bring spun\b/g, ' ').replace(/\bboot cut\b/g, 'bootcut');
  for (const [kind, re] of TYPE_RULES) {
    if (re.test(text)) {
      return [kind, isPin ? 'ref title' : 'title/url'];
    }
  }
  if (isPin && record && typeof record === 'object') {
    const sec = SECTION_TYPES[norm(record.section)];
    if (sec) return [sec, 'ref section'];
    return ['clothing', 'rss default'];
  }
  if (record && typeof record === 'object') {
    const archText = recordText(record, { includeUrl: false, includeArchetype: true });
    for (const [kind, re] of TYPE_RULES) {
      if (re.test(archText)) return [kind, 'image archetype'];
    }
  }
  return ['clothing', 'default'];
}

const COLOR_PATTERNS = {
  black: /\b(black|jet black|onyx|ebony|midnight(?!\s*(?:navy|blue)))\b/,
  white: /\b(white|ivory|off white|pearl)\b/,
  cream: /\b(cream|ecru|oatmeal|bone|eggshell)\b/,
  brown: /\b(brown|chocolate|espresso|cognac|mahogany|chestnut|mocha|cocoa|walnut|umber|russet|almond|saddle)\b/,
  tan: /\b(tan|camel|beige|khaki|taupe|sand|stone|caramel|nude)\b/,
  red: /\b(red|burgundy|maroon|wine|crimson|oxblood|ruby|brick|garnet|scarlet)\b/,
  pink: /\b(pink|rose|blush|magenta|fuchsia|mauve|berry)\b/,
  orange: /\b(orange|rust|terracotta|burnt orange|copper|coral)\b/,
  yellow: /\b(yellow|mustard|ochre|amber|gold|golden|honey)\b/,
  green: /\b(green|olive|sage|emerald|forest|hunter green|moss|army green|teal green|dark green)\b/,
  blue: /\b(blue|navy|teal|turquoise|cobalt|indigo|slate|aqua|sky blue|royal blue)\b/,
  purple: /\b(purple|violet|lavender|plum|eggplant|lilac)\b/,
  gray: /\b(gray|grey|charcoal|silver|pewter|heather|ash)\b/,
  multicolor: /\b(multicolor|multi color|rainbow|colorful|colourful)\b/,
};

const MATERIAL_PATTERNS = {
  knit: /\b(knit|knitted|knitting|chunky knit|cable knit|rib knit|boucle|sweater)\b/,
  leather: /\b(leather|genuine leather|patent leather|pebbled leather|croc|embossed leather|cowhide|lambskin|calfskin|suede leather)\b/,
  'faux leather': /\b(faux leather|vegan leather|pleather|pu leather)\b/,
  suede: /\b(suede|nubuck)\b/,
  corduroy: /\b(corduroy|cord)\b/,
  denim: /\b(denim|jean|jeans|chambray)\b/,
  wool: /\b(wool|cashmere|mohair|angora|merino|alpaca|tweed|felt)\b/,
  cotton: /\b(cotton|twill|canvas|terry)\b/,
  silk: /\b(silk|charmeuse)\b/,
  velvet: /\b(velvet|velour)\b/,
  satin: /\b(satin|silky)\b/,
  lace: /\b(lace|eyelet)\b/,
  crochet: /\b(crochet|crocheted)\b/,
  fur: /\b(fur|faux fur|shearling|mink|sheepskin|sherpa|fleece)\b/,
  nylon: /\b(nylon|mesh|neoprene)\b/,
  polyester: /\b(polyester|synthetic|microfiber)\b/,
  linen: /\b(linen|flax)\b/,
  beaded: /\b(beaded|sequin|sequined)\b/,
};

const SILHOUETTE_PATTERNS = {
  oversized: /\b(oversized|oversize|slouchy|relaxed fit|baggy|large)\b/,
  cropped: /\b(cropped|crop|short)\b/,
  fitted: /\b(fitted|slim fit|slim|bodycon|tailored)\b/,
  boxy: /\b(boxy|square cut|structured)\b/,
  longline: /\b(longline|long line|long|duster|ankle length|floor length|trench)\b/,
  'a-line': /\b(a line|princess cut|swing)\b/,
  'wide leg': /\b(wide leg|palazzo|flare|flared|bell bottom|bootcut)\b/,
  mini: /\b(mini|small)\b/,
  midi: /\b(midi|medium|mid length|calf high)\b/,
  maxi: /\b(maxi|knee high)\b/,
  puffer: /\b(puffer|quilted|padded)\b/,
  'bell sleeve': /\b(bell sleeve|bell sleeves|flare sleeve)\b/,
  'high neck': /\b(high neck|turtleneck|mock neck|funnel neck|collared)\b/,
  'v-neck': /\b(v neck|deep v)\b/,
  'zip up': /\b(zip up|zipper|zip)\b/,
  'button front': /\b(button front|button down|buttoned|double breasted|single breasted)\b/,
  'military cut': /\b(military cut|military|moto|bomber|aviator|utility|utilitarian)\b/,
  platform: /\b(platform|chunky|lug sole)\b/,
  'kitten heel': /\b(kitten heel|low heel)\b/,
  stiletto: /\b(stiletto|high heel|pump|pumps)\b/,
  wedge: /\b(wedge|wedges)\b/,
  'mary jane': /\b(mary jane|ankle strap)\b/,
  slingback: /\b(slingback|open back)\b/,
  mule: /\b(mule|slip on|clog)\b/,
  loafer: /\b(loafer|oxford|derby)\b/,
  'pointed toe': /\b(pointed toe|pointy toe)\b/,
  'square toe': /\b(square toe|box toe)\b/,
  'round toe': /\b(round toe|almond toe|closed toe)\b/,
  'shoulder bag': /\b(shoulder bag|baguette|hobo|ergo)\b/,
  crossbody: /\b(crossbody|messenger)\b/,
  satchel: /\b(satchel|tote|top handle)\b/,
  clutch: /\b(clutch|evening bag|pouch)\b/,
  belted: /\b(belted|buckle|buckles|front pockets|pocket|strap)\b/,
};

const PATTERN_PATTERNS = {
  plaid: /\b(plaid|tartan|checkered|checked|gingham|buffalo check|burberry)\b/,
  stripe: /\b(stripe|striped|pinstripe|contrast stitch)\b/,
  floral: /\b(floral|flower|botanical|embroidered|embroidery|rose)\b/,
  'animal print': /\b(animal print|leopard|zebra|snake|snakeskin|cheetah|croc|crocodile|alligator|reptile)\b/,
  paisley: /\b(paisley|boho print|tapestry)\b/,
  'polka dot': /\b(polka dot|spotted|dot)\b/,
  patchwork: /\b(patchwork|reworked|colorblock|color block|mosaic|pieced)\b/,
  textured: /\b(textured|pebbled|embossed|quilted|beaded|braided|woven|ribbed|cable knit|curly|chunky knit|patterned|pattern)\b/,
  graphic: /\b(graphic|logo|monogram|printed|print|logo lock)\b/,
  hardware: /\b(pierced|studded|rivet|buckle|buckles|horsebit|hardware|chain|metal)\b/,
  houndstooth: /\b(houndstooth|argyle|fair isle|geometric)\b/,
  solid: /\b(solid|plain|minimal)\b/,
};

const STYLE_PATTERNS = {
  y2k: /\b(y2k|2000s|early 2000s|rocawear|true religion|ed hardy|phat farm|fubu|southpole|baby phat|pelle pelle|juicy|bebe|von dutch|l a m b|tory burch|mcbling)\b/,
  alt: /\b(alt|alternative|killstar|new rock|buffalo|pierced|studded|edgy)\b/,
  goth: /\b(goth|gothic|dark romantic|whimsigoth|vamp)\b/,
  grunge: /\b(grunge|distressed|90s|slouchy|moto|aviator)\b/,
  punk: /\b(punk|buckle|buckles|hardware|combat|chain)\b/,
  streetwear: /\b(streetwear|urban|hip hop|workwear|oversized|bomber|puffer|sneaker|jammers|nike|new balance|skechers)\b/,
  boho: /\b(boho|bohemian|hippie|paisley|floral|70s|tapestry|etro|beaded|embroidered)\b/,
  western: /\b(western|cowboy|cowgirl|rodeo|suede|fringe|shearling|saddle)\b/,
  preppy: /\b(preppy|ivy league|classic|tailored|coach|dooney|brighton|etienne aigner|marlboro|st johns bay|penny coat|mary jane|loafer|horsebit)\b/,
  luxury: /\b(luxury|designer|dior|prada|burberry|miu miu|gucci|fendi|chanel|versace|louis vuitton|balenciaga|celine)\b/,
  coquette: /\b(coquette|bow|kitten heel|slingback|princess cut|bell sleeve|lace|romantic)\b/,
  utilitarian: /\b(utilitarian|industrial|military|workwear|cargo|front pockets|utility)\b/,
  grandpa: /\b(grandpa|retro|80s|70s|vintage|antique|nostalgic)\b/,
  minimalist: /\b(minimalist|minimal|sleek|modern|clean)\b/,
};

const COLOR_FAMILIES = [
  new Set(['black', 'gray', 'brown']),
  new Set(['brown', 'tan', 'cream', 'orange', 'green']),
  new Set(['red', 'pink', 'orange', 'yellow', 'brown']),
  new Set(['blue', 'purple', 'green', 'gray']),
  new Set(['white', 'cream', 'tan', 'gray']),
];

const MATERIAL_FAMILIES = [
  new Set(['leather', 'faux leather', 'suede']),
  new Set(['knit', 'wool', 'fur', 'crochet']),
  new Set(['cotton', 'linen', 'denim', 'corduroy']),
  new Set(['silk', 'satin', 'velvet', 'lace']),
  new Set(['nylon', 'polyester']),
];

const STYLE_FAMILIES = [
  new Set(['alt', 'goth', 'grunge', 'punk']),
  new Set(['y2k', 'streetwear', 'grunge']),
  new Set(['preppy', 'luxury', 'grandpa', 'minimalist']),
  new Set(['boho', 'coquette', 'western']),
];

const DEFAULT_MATERIAL_BY_TYPE = {
  handbag: 'leather',
  shoe: 'leather',
  outerwear: 'fabric',
  knitwear: 'knit',
  hoodie: 'cotton',
  pants: 'denim',
  skirt: 'fabric',
  dress: 'fabric',
  shirt: 'cotton',
};

function extractFrom(rawText, patterns) {
  let text = rawText;
  if (patterns === MATERIAL_PATTERNS) {
    text = text.replace(/\b(faux|vegan) leather\b/g, 'pleather');
  }
  if (patterns === COLOR_PATTERNS) {
    text = text.replace(
      /\b(silver|gold|brass|bronze|pewter)\s+(buckle|buckles|hardware|chain|button|buttons|zip|zipper|ring|studs|detail|detailing|trim)\b/g,
      ' ',
    );
  }
  if (patterns === PATTERN_PATTERNS) {
    text = text.replace(/\bo ring\b|\bring spun\b/g, ' ');
  }
  const hits = Object.entries(patterns)
    .filter(([, re]) => re.test(text))
    .map(([name]) => name)
    .sort();
  if (patterns === COLOR_PATTERNS && !hits.length && /\bdenim\b/.test(text)) {
    return ['blue'];
  }
  return hits;
}

function extractWithSources(record, patterns, dimName, isPin = false) {
  const primaryText = recordText(record, { includeUrl: !isPin, includeArchetype: false });
  const hits = extractFrom(primaryText, patterns);
  if (hits.length) {
    return [hits, isPin ? 'ref title' : 'title/url'];
  }
  if (!isPin && record && typeof record === 'object') {
    const archText = recordText(record, { includeUrl: false, includeArchetype: true });
    const archHits = extractFrom(archText, patterns);
    if (archHits.length) {
      return [archHits, 'image archetype'];
    }
  }
  const [kind] = typeWithSource(record, isPin);
  if (dimName === 'pattern') return [['solid'], 'default'];
  if (dimName === 'silhouette') return [['standard cut'], 'default'];
  if (dimName === 'style') return [['vintage'], 'default'];
  if (dimName === 'material') return [[DEFAULT_MATERIAL_BY_TYPE[kind] || 'mixed fabric'], 'type default'];
  if (dimName === 'color') return [['neutral'], 'default'];
  return [['standard'], 'default'];
}

function sameFamily(leftVals, rightVals, families) {
  const lset = new Set(leftVals);
  const rset = new Set(rightVals);
  return families.some((f) => {
    let hasL = false;
    let hasR = false;
    for (const v of lset) if (f.has(v)) hasL = true;
    for (const v of rset) if (f.has(v)) hasR = true;
    return hasL && hasR;
  });
}

function compareDim(leftVals, leftSrc, rightVals, rightSrc, dimName) {
  const rset = new Set(rightVals);
  const shared = leftVals.filter((v) => rset.has(v)).sort();
  const leftDef = leftSrc.includes('default');
  const rightDef = rightSrc.includes('default');
  const bothInferred = leftDef && rightDef;
  const oneInferred = leftDef || rightDef;

  if (shared.length) {
    if (bothInferred) return ['partial', `Both inferred as ${shared.join(', ')}`];
    if (oneInferred) return ['partial', `Overlap via fallback: ${shared.join(', ')}`];
    return ['match', `Shared: ${shared.join(', ')}`];
  }
  if (dimName === 'color' && sameFamily(leftVals, rightVals, COLOR_FAMILIES)) {
    return ['partial', 'Related color family'];
  }
  if (dimName === 'material' && sameFamily(leftVals, rightVals, MATERIAL_FAMILIES)) {
    return ['partial', 'Related material family'];
  }
  if (dimName === 'style' && sameFamily(leftVals, rightVals, STYLE_FAMILIES)) {
    return ['partial', 'Related vibe / aesthetic'];
  }
  if (dimName === 'pattern' && (leftVals.includes('textured') || rightVals.includes('textured')) && !leftVals.includes('solid') && !rightVals.includes('solid')) {
    return ['partial', 'Both non-solid / patterned'];
  }
  if (oneInferred) {
    return ['partial', 'One side inferred from defaults'];
  }
  return ['conflict', `${leftVals.slice(0, 2).join(', ')} vs ${rightVals.slice(0, 2).join(', ')}`];
}

function field(record, names) {
  if (!record || typeof record !== 'object') return '';
  for (const name of names) {
    if (record[name]) return norm(record[name]);
  }
  const aspects = record.item_aspects || record.localizedAspects;
  if (aspects && typeof aspects === 'object' && !Array.isArray(aspects)) {
    const normalized = {};
    for (const [k, v] of Object.entries(aspects)) {
      normalized[norm(k).replace(/ /g, '_')] = v;
    }
    for (const name of names) {
      if (normalized[name]) return norm(normalized[name]);
    }
  }
  return '';
}

function brandPair(listing, pin) {
  return [field(listing, ['brand', 'manufacturer']), field(pin, ['brand', 'manufacturer'])];
}

const NON_IDENTITY = new Set(`
vintage retro y2k 90s 80s 70s new used rare authentic style fashion women woman
mens men unisex black white brown tan beige red blue green pink purple yellow
orange gray grey silver gold cream leather suede canvas denim cotton wool silk
nylon polyester fabric metal plastic small medium large handbag purse bag shoe
shoes boot boots coat jacket pants jeans dress shirt top skirt scarf sweater
blazer hoodie sandal sneaker heel wallet crossbody shoulder tote
`.trim().split(/\s+/));

function identityTokens(record) {
  const text = recordText(record, { includeUrl: false, includeArchetype: false });
  const matches = text.match(/[a-z0-9]{3,}/g) || [];
  return new Set(matches.filter((t) => !NON_IDENTITY.has(t)));
}

function hasIdentityEvidence(listing, pin) {
  if (!listing || !pin || typeof listing !== 'object' || typeof pin !== 'object') return false;
  for (const key of ['model', 'model_name', 'mpn', 'sku', 'product_id']) {
    const l = field(listing, [key]);
    const r = field(pin, [key]);
    if (l && r && l === r) return true;
  }
  const [lb, rb] = brandPair(listing, pin);
  if (lb && rb && lb !== rb) return false;
  const brand = lb || rb;
  if (!brand) return false;
  const lt = identityTokens(listing);
  const rt = identityTokens(pin);
  const brandParts = brand.split(/\s+/).filter(Boolean);
  if (lb && !rb && !brandParts.every((p) => rt.has(p))) return false;
  if (rb && !lb && !brandParts.every((p) => lt.has(p))) return false;
  const bset = new Set(brandParts);
  for (const tok of lt) {
    if (rt.has(tok) && !bset.has(tok)) return true;
  }
  return false;
}

function analyzeMatchEvidence(listing, pin) {
  const [lType, lTypeSrc] = typeWithSource(listing, false);
  const [rType, rTypeSrc] = typeWithSource(pin, true);
  let typeState = 'conflict';
  let typeNote = `${lType} ≠ ${rType}`;
  if (lType === rType) {
    typeState = 'match';
    typeNote = `${lType} = ${rType}`;
  } else if ((lType === 'clothing' && APPAREL_TYPES.has(rType)) || (rType === 'clothing' && APPAREL_TYPES.has(lType))) {
    typeState = 'partial';
    typeNote = `${lType} ~ ${rType} (broad apparel category)`;
  }

  const detail = {
    type: {
      listing: [lType],
      reference: [rType],
      listingSource: lTypeSrc,
      refSource: rTypeSrc,
      status: typeState,
      note: typeNote,
    },
  };

  const evidence = {};
  const specs = [
    ['color', COLOR_PATTERNS],
    ['material', MATERIAL_PATTERNS],
    ['silhouette', SILHOUETTE_PATTERNS],
    ['style', STYLE_PATTERNS],
    ['pattern', PATTERN_PATTERNS],
  ];
  for (const [dimName, patterns] of specs) {
    const [lVals, lSrc] = extractWithSources(listing, patterns, dimName, false);
    const [rVals, rSrc] = extractWithSources(pin, patterns, dimName, true);
    const [status, note] = compareDim(lVals, lSrc, rVals, rSrc, dimName);
    evidence[dimName] = status;
    detail[dimName] = {
      listing: lVals,
      reference: rVals,
      listingSource: lSrc,
      refSource: rSrc,
      status,
      note,
    };
  }
  return { lType, rType, typeState, evidence, detail };
}

function isDefaultSrc(src) {
  return /default/i.test(String(src || ''));
}

function isSoftInferredSrc(src) {
  return /archetype|section/i.test(String(src || ''));
}

function inferredScoringMetrics(detail) {
  let penaltyMult = 1;
  let explicitNonType = 0;
  let inferredDims = 0;
  let defaultDims = 0;

  const tRow = detail.type || {};
  const tL = tRow.listingSource || '';
  const tR = tRow.refSource || '';
  const tHasDefault = isDefaultSrc(tL) || isDefaultSrc(tR);
  if (isDefaultSrc(tL) && isDefaultSrc(tR)) {
    penaltyMult *= 0.86;
    inferredDims++;
    defaultDims++;
  } else if (tHasDefault) {
    penaltyMult *= 0.92;
    inferredDims++;
    defaultDims++;
  } else if (isSoftInferredSrc(tL) || isSoftInferredSrc(tR)) {
    penaltyMult *= 0.97;
    inferredDims++;
  }

  const explicitFlags = {};
  for (const dim of ['color', 'material', 'silhouette', 'style', 'pattern']) {
    const row = detail[dim] || {};
    const lSrc = row.listingSource || '';
    const rSrc = row.refSource || '';
    const lDef = isDefaultSrc(lSrc);
    const rDef = isDefaultSrc(rSrc);
    const lSoft = isSoftInferredSrc(lSrc);
    const rSoft = isSoftInferredSrc(rSrc);
    const bothExplicit = !(lDef || rDef || lSoft || rSoft);
    explicitFlags[dim] = bothExplicit;
    if (bothExplicit) {
      explicitNonType++;
    } else {
      inferredDims++;
      if (lDef && rDef) {
        penaltyMult *= 0.90;
        defaultDims++;
      } else if (lDef || rDef) {
        penaltyMult *= 0.94;
        defaultDims++;
      } else {
        penaltyMult *= 0.97;
      }
    }
  }

  const capTable = [0.42, 0.58, 0.70, 0.82, 0.90, 0.94];
  let scoreCap = capTable[Math.min(explicitNonType, capTable.length - 1)];
  const inferredCapTable = [0.94, 0.88, 0.80, 0.68, 0.55, 0.48, 0.40];
  scoreCap = Math.min(scoreCap, inferredCapTable[Math.min(inferredDims, inferredCapTable.length - 1)]);
  if (tHasDefault) scoreCap = Math.min(scoreCap, 0.45);

  return {
    penaltyMult,
    explicitDims: explicitNonType,
    inferredDims,
    defaultDims,
    scoreCap,
    explicitFlags,
    typeHasDefault: tHasDefault,
  };
}

function evidenceSummary(evidence, identity, brandConflict, inferredDims = 0, penaltyPct = 0) {
  const parts = [];
  if (identity) parts.push('Brand/model agree');
  else if (brandConflict) parts.push('Different brands');
  const labels = {
    color: ['color match', 'color conflict'],
    material: ['fabric match', 'fabric conflict'],
    silhouette: ['silhouette match', 'silhouette conflict'],
    pattern: ['pattern match', 'pattern conflict'],
    style: ['vibe match', 'vibe conflict'],
  };
  for (const dim of ['color', 'material', 'silhouette', 'pattern', 'style']) {
    const st = evidence[dim];
    if (st === 'match') parts.push(labels[dim][0]);
    else if (st === 'conflict') parts.push(labels[dim][1]);
  }
  if (inferredDims > 0) {
    parts.push(`${inferredDims} inferred${penaltyPct > 0 ? ` (−${penaltyPct}%)` : ''}`);
  }
  return parts.length ? parts.join(' · ') : 'Visual embedding only';
}

function calibratedSimilarity(rawScore, listing, pin, analysis, metrics, identity, brandConflict, exact = false) {
  const raw = Math.max(0, Math.min(1, Number(rawScore) || 0));
  if (isExcludedListing(listing) || isExcludedReference(pin)) return 0;
  if (exact) return Math.min(0.6, raw);
  if (analysis.typeState === 'conflict') {
    return Number(Math.min(0.45, raw * 0.45).toFixed(4));
  }

  let score = 0.38 + raw * 0.42;
  const weights = {
    color: [0.04, 0.015, 0.78],
    material: [0.04, 0.015, 0.78],
    silhouette: [0.03, 0.01, 0.84],
    pattern: [0.025, 0.008, 0.92],
    style: [0.015, 0.005, 0.95],
  };
  for (const [dim, [addM, addP, mulC]] of Object.entries(weights)) {
    const st = analysis.evidence[dim];
    if (metrics.explicitFlags[dim]) {
      if (st === 'match') score += addM;
      else if (st === 'partial') score += addP;
      else if (st === 'conflict') score *= mulC;
    } else {
      const row = analysis.detail[dim] || {};
      if (!isDefaultSrc(row.listingSource) && !isDefaultSrc(row.refSource) && st === 'conflict') {
        score *= mulC;
      }
    }
  }
  if (brandConflict) score *= 0.85;
  score *= metrics.penaltyMult;
  const explicitMatches = ['color', 'material', 'silhouette', 'pattern'].filter(
    (k) => metrics.explicitFlags[k] && analysis.evidence[k] === 'match',
  ).length;
  if (identity && raw >= 0.75 && explicitMatches >= 1 && !brandConflict && metrics.explicitDims >= 2) {
    score = Math.max(score, Math.min(metrics.scoreCap, 0.87 + (raw - 0.75) * 0.25));
  }
  return Number(Math.max(0, Math.min(metrics.scoreCap, score)).toFixed(4));
}

function loadRssTitleMap() {
  const map = new Map();
  if (!fs.existsSync(RSS_CACHE_PATH)) return map;
  try {
    const cache = JSON.parse(fs.readFileSync(RSS_CACHE_PATH, 'utf8'));
    for (const item of cache.items || []) {
      if (item && item.src && item.title) {
        map.set(item.src, String(item.title).trim());
      }
    }
  } catch {
    // Ignore cache parse issues
  }
  return map;
}

function main() {
  const data = JSON.parse(fs.readFileSync(LISTINGS_PATH, 'utf8'));
  const rssTitles = loadRssTitleMap();
  const listings = Array.isArray(data.listings) ? data.listings : [];

  const dims = ['type', 'color', 'material', 'silhouette', 'style', 'pattern'];
  const stats = {
    listings: listings.length,
    matches: 0,
    localMatches: 0,
    rssMatches: 0,
    qualifiedMatches: 0,
    beforeUnknown: Object.fromEntries(dims.map((d) => [d, 0])),
    after: Object.fromEntries(dims.map((d) => [d, { match: 0, partial: 0, conflict: 0, unknown: 0 }])),
    sourceBreakdown: Object.fromEntries(dims.map((d) => [d, { listing: {}, reference: {} }])),
  };

  let pinterestMatchedActive = 0;
  let searchFallbacks = 0;
  const minMatch = Number(data.shop_all?.minimum_pinterest_match ?? 0.5);
  const target = Number(data.shop_all?.target ?? 200);
  let activeCount = 0;

  for (const listing of listings) {
    if (listing.active !== false) activeCount++;
    const matches = Array.isArray(listing.pinMatches) ? listing.pinMatches : [];
    const updatedMatches = [];

    for (const m of matches) {
      stats.matches++;
      const src = String(m.src || '');
      const isLocal = /^Pins\//i.test(src);
      if (isLocal) stats.localMatches++;
      else stats.rssMatches++;

      const prevEv = m.evidence && typeof m.evidence === 'object' ? m.evidence : {};
      if (!m.item_type || m.item_type === 'unknown' || !m.listing_type || m.listing_type === 'unknown') {
        stats.beforeUnknown.type++;
      }
      for (const d of ['color', 'material', 'silhouette', 'style', 'pattern']) {
        if (!prevEv[d] || prevEv[d] === 'unknown') stats.beforeUnknown[d]++;
      }

      const rawTitle = String(m.title || '').trim();
      const effectiveTitle = rawTitle || rssTitles.get(src) || prettifyFilenameFromSrc(src);
      const pinObj = {
        src,
        url: m.url || '',
        board: m.board || 'Pinterest',
        section: m.section || '',
        title: effectiveTitle,
      };

      const rawSim = m.raw_sim != null ? Number(m.raw_sim) : Number(m.sim || 0);
      const exactReused = Boolean(m.image_reuse_warning);
      const [lb, rb] = brandPair(listing, pinObj);
      const brandConflict = Boolean(lb && rb && lb !== rb);
      const identity = hasIdentityEvidence(listing, pinObj);
      const analysis = analyzeMatchEvidence(listing, pinObj);
      const metrics = inferredScoringMetrics(analysis.detail);
      const sim = calibratedSimilarity(rawSim, listing, pinObj, analysis, metrics, identity, brandConflict, exactReused);

      const explicitMatches = ['color', 'material', 'silhouette', 'pattern'].filter(
        (k) => metrics.explicitFlags[k] && analysis.evidence[k] === 'match',
      ).length;
      const qualified = Boolean(
        !exactReused &&
          !isExcludedListing(listing) &&
          !isExcludedReference(pinObj) &&
          analysis.typeState === 'match' &&
          !metrics.typeHasDefault &&
          (identity || explicitMatches >= 1),
      );
      if (qualified) stats.qualifiedMatches++;

      const baseEst = 0.38 + rawSim * 0.42;
      let penaltyPct = metrics.inferredDims > 0 ? Math.max(0, Math.round((1 - metrics.penaltyMult) * 100)) : 0;
      if (sim < baseEst && metrics.inferredDims > 0) {
        penaltyPct = Math.max(penaltyPct, Math.round((1 - sim / Math.max(baseEst, 0.01)) * 100));
      }

      for (const d of dims) {
        const entry = analysis.detail[d];
        const st = entry.status;
        if (stats.after[d][st] == null) stats.after[d].unknown++;
        else stats.after[d][st]++;
        stats.sourceBreakdown[d].listing[entry.listingSource] =
          (stats.sourceBreakdown[d].listing[entry.listingSource] || 0) + 1;
        stats.sourceBreakdown[d].reference[entry.refSource] =
          (stats.sourceBreakdown[d].reference[entry.refSource] || 0) + 1;
      }

      updatedMatches.push({
        ...m,
        title: rawTitle || (isLocal ? effectiveTitle : rssTitles.get(src) || ''),
        sim: Number(sim.toFixed(3)),
        raw_sim: Number(rawSim.toFixed(3)),
        item_type: analysis.rType,
        listing_type: analysis.lType,
        exact: false,
        image_reuse_warning: exactReused,
        same_model_evidence: identity,
        evidence: analysis.evidence,
        evidence_detail: analysis.detail,
        qualified_visual_match: qualified,
        explicit_dims: metrics.explicitDims,
        inferred_dims: metrics.inferredDims,
        inferred_penalty_pct: penaltyPct,
        score_cap: metrics.scoreCap,
        match_reason: evidenceSummary(analysis.evidence, identity, brandConflict, metrics.inferredDims, penaltyPct),
      });
    }

    updatedMatches.sort((a, b) => (b.sim - a.sim) || (b.raw_sim - a.raw_sim));
    listing.pinMatches = updatedMatches;

    const qualifiedNonReused = updatedMatches.filter((m) => m.qualified_visual_match && !m.image_reuse_warning);
    const bestQual = qualifiedNonReused[0] || null;
    const bestScore = bestQual ? Number(bestQual.sim || 0) : 0;

    if (bestQual) {
      listing.sim = Number(bestScore.toFixed(3));
      listing.visual_similarity = Number(bestScore.toFixed(3));
      listing.pin = bestQual.src || listing.pin || '';
      listing.pinUrl = bestQual.url || listing.pinUrl || '';
    } else {
      listing.sim = 0;
      listing.visual_similarity = 0;
    }

    const isPinterestTier = listing.active !== false && bestScore >= minMatch;
    listing.shop_all_match_tier = isPinterestTier ? 'pinterest' : 'search';
    if (listing.active !== false) {
      if (isPinterestTier) pinterestMatchedActive++;
      else searchFallbacks++;
    }
  }

  data.matching_recomputed_at = new Date().toISOString();
  data.matching_stats = {
    total_matches: stats.matches,
    local_matches: stats.localMatches,
    rss_matches: stats.rssMatches,
    qualified_matches: stats.qualifiedMatches,
    dimensions: stats.after,
  };
  if (data.shop_all && typeof data.shop_all === 'object') {
    data.shop_all.active_listings = activeCount;
    data.shop_all.pinterest_matched_active = pinterestMatchedActive;
    data.shop_all.search_parameter_fallbacks = searchFallbacks;
    data.shop_all.remaining_to_target = Math.max(0, target - pinterestMatchedActive);
    data.shop_all.target_met = pinterestMatchedActive >= target;
  }

  const tmpPath = `${LISTINGS_PATH}.tmp`;
  fs.writeFileSync(tmpPath, JSON.stringify(data, null, 2));
  fs.renameSync(tmpPath, LISTINGS_PATH);

  console.log('=== Recompute Summary ===');
  console.log(`Listings: ${stats.listings}, Total pinMatches: ${stats.matches} (local: ${stats.localMatches}, rss: ${stats.rssMatches})`);
  console.log(`Qualified matches: ${stats.qualifiedMatches}, Pinterest-matched active (>=${minMatch}): ${pinterestMatchedActive}, Search fallbacks: ${searchFallbacks}`);
  console.log('\nBefore unknown -> After (match / partial / conflict / unknown):');
  for (const d of dims) {
    const a = stats.after[d];
    console.log(`  ${d.padEnd(11)} before_unk=${String(stats.beforeUnknown[d]).padStart(4)}  ->  match=${String(a.match).padStart(4)}  partial=${String(a.partial).padStart(4)}  conflict=${String(a.conflict).padStart(4)}  unknown=${a.unknown}`);
  }
  console.log('\nSource breakdown:');
  for (const d of dims) {
    console.log(`  ${d}: listing=${JSON.stringify(stats.sourceBreakdown[d].listing)}  ref=${JSON.stringify(stats.sourceBreakdown[d].reference)}`);
  }

  const totalUnknown = dims.reduce((sum, d) => sum + stats.after[d].unknown, 0);
  if (totalUnknown > 0) {
    console.error(`ERROR: ${totalUnknown} unknown values remain!`);
    process.exit(1);
  }
  console.log('\n✓ Zero unknown values across all dimensions and matches.');
}

main();
