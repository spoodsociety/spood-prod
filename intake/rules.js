// Etsy sale -> Production lines. Read-only test rules, v1 (Dec 8, 2026).
// Every rule here comes from a trusted entry in Production or from an owner's stated rule.
// flag kinds: owner = an owner decides, guess = no entered example yet, norule = nothing written for it.
(function (root) {
  const COLORS = {
    'sakura pink (matte)': 'Light Pink', 'glow-in-the-dark': 'GITD Green', 'glow green': 'GITD Green',
    'silk white': 'White Silk', 'white silk': 'White Silk', 'clear': 'Translucent', 'translucent': 'Translucent', 'translucent clear': 'Translucent',
    'grape jelly': 'Translucent Purple', 'grape jelly translucent': 'Translucent Purple',
    'sunshine yellow': 'Sunshine Yellow (Matte)', 'pink (pictured)': 'Pink', 'cherry red': 'Red',
    // Shopify wordings. White/Black on a coffin is the Oreo Marble coffin (Frankie, Dec 12).
    'glow-in-the-dark green': 'GITD Green', 'glow in the dark green': 'GITD Green', 'white/black': 'Oreo Marble'
  };
  const decode = s => String(s == null ? '' : s).replace(/&amp;/g, '&').replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&lt;/g, '<').replace(/&gt;/g, '>').trim();
  const color = v => { const d = decode(v); return COLORS[d.toLowerCase()] || d; };
  const L = (name, attrs, extra) => Object.assign({ name, attrs: (attrs || []).filter(Boolean), qty: 1 }, extra || {});
  const show = l => l.name + (l.attrs.length ? ' (' + l.attrs.join(', ') + ')' : '');

  function reader(tx) {
    const opts = (tx.o || []).map(([n, v]) => [decode(n).replace(/^_+/, ''), decode(v)]); // Shopify hides option names behind a leading underscore
    // Every option a rule reads is remembered, so an option no rule read can be flagged on the order (Frankie, Dec 17).
    const used = new Set();
    const get = re => { const f = opts.find(([n]) => re.test(n)); if (f) used.add(f[0]); return f ? f[1] : ''; };
    const use = n => used.add(n);
    const unused = () => opts.filter(([n, v]) => !used.has(n) && !/^tpo_/i.test(n) && String(v).trim() !== '');
    return { opts, get, use, unused };
  }
  const isNo = v => !v || /^no\b/i.test(v);

  // Door and size menu ("Enclosure Type" on some listings, "Enclosure Size" on others).
  let CHECKS = []; // what the rule could not line up with the sale's own details, for the item being read
  function door(v) {
    if (v && !/small|large|4\s*["”]?\s*x\s*4|6\s*["”]?\s*x\s*6|8\s*["”]?\s*x\s*8/i.test(v)) CHECKS.push('Enclosure size not recognized: ' + v);
    const large = /large|6["”\s]*x\s*6/i.test(v); // Shopify writes 6x6x10 or 6"x6"x10"
    const d = /magnet/i.test(v) ? 'magnetic' : /latch/i.test(v) ? 'latch' : '';
    return { large, d, stated: !!d || large };
  }
  // A sale from before the listing had a door menu says only a size: default to latch (Frankie, Dec 9).
  const enclosure = e => L('Enclosure', e.large ? ['Large'] : e.d === 'magnetic' ? ['Small', 'Magnetic'] : ['Small']);
  // Pieces sized to the enclosure door follow the enclosure (Dec 5).
  const fit = e => e.large ? 'Large' : e.d === 'magnetic' ? 'Magnetic, Small' : 'Latch, Small';
  const piece = e => e.large ? 'Large' : 'Small';

  function climb(r) {
    const v = r.get(/^(wall climb|climbing wall\s*\(?size)/i); // Etsy "Wall Climb (Sizes)"; Shopify "Wall Climb Size", "Climbing Wall Size", "Climbing Wall (Size)"
    const c = r.get(/custom wall climb size/i);
    if (/custom/i.test(v)) return { size: 'Custom', note: c };
    return { size: /large/i.test(v) ? 'Large' : 'Small', note: '' };
  }
  function floorSize(r) {
    const v = r.get(/^enclosure size/i), m = r.get(/measurements/i);
    // Shopify floors have only a typed measurement; "SpoodSociety Small" or "4x4x8" typed there means the Small enclosure, not a custom size
    if (!v && /spoodsociety\s+small|^\s*4\s*x\s*4\s*x\s*8/i.test(m)) return { size: 'Latch, Small', note: /^\s*(spoodsociety\s+small(\s+enclosure)?|4\s*x\s*4\s*x\s*8)\s*$/i.test(m) ? '' : m };
    if (!v && /spoodsociety\s+large|^\s*6\s*x\s*6\s*x\s*10/i.test(m)) return { size: 'Large', note: /^\s*(spoodsociety\s+large(\s+enclosure)?|6\s*x\s*6\s*x\s*10)\s*$/i.test(m) ? '' : m };
    if (/custom/i.test(v) || m) return { size: 'Custom', note: m };
    return { size: /large/i.test(v) ? 'Large' : 'Latch, Small', note: '' };
  }
  const BOWL = { woodland: 'Sage Green', bigfoot: 'Sage Green', cosmic: 'Taro Purple', celestial: 'Taro Purple' };
  function addons(r, coll) {
    const out = [];
    for (const [n, v] of r.opts) {
      if (!/add-?on|starter kit/i.test(n)) continue;
      r.use(n); if (isNo(v)) continue;
      if (!/kit|^yes|hides?|bowl/i.test(v)) CHECKS.push('Add-on not recognized: ' + v);
      if (/kit|^yes/i.test(v)) out.push(L('Starter Kit', [], { addon: 1 }));
      const h = v.match(/(\d+)\s+(silk\s+)?hides?/i);
      if (h) out.push(L('Silk Cocoon Hide', [], Object.assign({ addon: 1, qty: +h[1] }, +h[1] > 1 ? { flag: 'guess', why: 'No entered example of this add-on yet' } : null)));
      if (/bowl/i.test(v)) out.push(L('Bowl Feeder', ['Small', BOWL[coll] || 'White'], { addon: 1 }));
    }
    return out;
  }
  const G = why => ({ flag: 'guess', why: why || 'No entered example yet' });
  const O = why => ({ flag: 'owner', why });

  const floorListing = (name, c1, c2) => r => { const f = floorSize(r); return [L(name, [f.size, [color(r.get(c1)), color(r.get(c2))].filter(Boolean).join(' + ')], { note: f.note })]; };
  const single = (name, attrs, extra) => () => [L(name, attrs, extra)];

  // A listing titled "Enclosure Accessories" is not a full enclosure: its rule adds a floor, a floor wrap or a background only when that listing itself says it includes one (Frankie, Dec 16). None of the seven does.
  const LISTINGS = {
    '4588577299': r => { // Silk Cocoon Hide
      // Set of 3 is 3 hides (Frankie, Dec 8). A mount choice that names the 3-pack is a 3-pack too, even when Quantity says Single
      // (Frankie, Dec 17, on receipt 4284447146: "the cocoon hide should be a 3pk for that etsy listing"); that sale is flagged, since the two options disagree.
      const qv = r.get(/^quantity/i), mv = r.get(/magnet placement/i), three = /3/.test(qv) || /3\s*-?\s*p(ac)?k/i.test(mv);
      if (three && qv && !/3/.test(qv)) CHECKS.push('Quantity says ' + qv + ' but the mount is ' + mv + ': entered as 3');
      return [L('Silk Cocoon Hide', [], { note: mv, qty: three ? 3 : 1 })];
    },
    '4548679881': r => [L('Mystery Bundle', [], { note: r.opts.map(o => o[1]).join(' · ') })], // made by hand from blemish batches, not inventoried (Frankie, Dec 8)
    '4547226088': r => [L('Moon Hide', [/sling/i.test(r.get(/moon size/i)) ? 'Sling Size' : 'Small', color(r.get(/moon color/i))])],
    '4547759093': r => [L('UFO Hide', [/sling/i.test(r.get(/ufo hide size/i)) ? 'Sling Size' : 'Small', color(r.get(/ufo hide color/i))])],
    '4547201464': single('Starter Kit'),
    '4552496316': single('Ghost Hide'),
    '4609320626': single('Stocking Hide', ['Small']),
    '4609338742': r => { const c = climb(r); return [L('Christmas Tree Climb', [c.size], { note: c.note })]; },
    '4580787812': r => [L('Seashell Hide', ['Small', color(r.get(/shell color/i))], { note: r.get(/magnet placement/i) })],
    '4547785619': r => [L('Puffy Cloud Ledge Set', ['Small', color(r.get(/cloud color/i))])],
    '4547791011': r => { const c = climb(r); return [L('Cosmic Wall Climb', [c.size, color(r.get(/climbing wall color/i))], { note: c.note })]; },
    '4547783368': r => { const c = climb(r); return [L('Galaxy Wall Climb', [c.size, color(r.get(/color options/i))], { note: c.note })]; },
    '4550724977': floorListing('Checkered Floor', /^color 1/i, /^color 2/i),
    '4581048675': floorListing('Heart Web Floor', /spider ?web color/i, /background color/i),
    '4581274479': floorListing('Starburst Floor', /starbursts? color/i, /background color/i) /* listing order: design color, then background (Frankie, Dec 13) */,
    '4580056783': floorListing('Moon + Star Floor', /moon \+ star color/i, /background color/i),
    '4580612160': r => r.get(/^color 1/i) ? floorListing('Checkered Wavy Floor', /^color 1/i, /^color 2/i)(r).map(l => Object.assign(l, G('From one entry in Production: Color 1 and Color 2 on this listing were entered as a Checkered Wavy Floor'))) : floorListing('Moon + Star Floor', /moon \+ star color/i, /background color/i)(r),
    '4582719331': r => { const f = floorSize(r); return /snow/i.test(r.get(/terrain/i)) ? [L('Snow Floor', [f.size, 'White'], { note: f.note })] : /sand/i.test(r.get(/terrain/i)) ? [L('Sandy Floor', [f.size, 'Bone White'], Object.assign({ note: f.note }, G('From one entry in Production')))] : null; },
    '4579159503': r => { const c = climb(r); return [L('Stocking Hide', ['Small']), L('Christmas Tree Climb', [c.size], { note: c.note }), L('Fireplace Ledge', ['Small']), L('Snow Window Ledge', ['Small'])].concat(addons(r)); },
    '4555407223': r => { const c = climb(r); return [L('Acorn Hide'), L('Mushroom Ledge', ['Red + White']), L('Log Ledge Set', ['Small', 'Coffee Brown']), L('Branch Climb', [c.size, 'Coffee Brown'], { note: c.note })].concat(addons(r, 'woodland')); }, // Coffee Brown applies to the accessory set too (Frankie, Dec 9)
    '4549278976': r => { const c = climb(r); return [L('Ghost Hide'), L('Bat Ledge Set', ['Small', 'Black']), L('Haunted Web Climb', [c.size, 'Black'], { note: c.note })].concat(addons(r)); },
    '4545928285': r => { const c = climb(r); return [L('Coffin Hide', [color(r.get(/coffin color/i))]), L('Cathedral Window Ledge', ['Small', 'Black']), L('Gothic Web Climb', [c.size, 'Black'], { note: c.note })].concat(addons(r)); },
    '4541733966': r => { const c = climb(r); return [L('Moon Hide', ['Small', color(r.get(/^moon hide/i))]), L('Galaxy Wall Climb', [c.size, color(r.get(/^climbing wall/i))], { note: c.note }), L('Puffy Cloud Ledge Set', ['Small', 'White'])].concat(addons(r)); },
    '4566386113': r => { const c = climb(r); return [L('Yeti Hide', ['Small', color(r.get(/hide color/i))]), L('Snow Ledge Set', ['Small', 'White']), L('Mountain Climb', [c.size], { note: c.note })].concat(addons(r)); },
    '4544043767': r => { // UFO accessory set
      const c = climb(r), out = [];
      out.push(L('UFO Hide', [/sling/i.test(r.get(/ufo hide size/i)) ? 'Sling Size' : 'Small', color(r.get(/^ufo hide( color)?$/i))]));
      out.push(L('Cosmic Wall Climb', [c.size, color(r.get(/climbing wall/i))], { note: c.note }));
      if (!isNo(r.get(/^cloud ledge/i))) out.push(L('Cosmic Cloud Ledge', ['Small', color(r.get(/^cloud ledge/i))]));
      if (!isNo(r.get(/space rock ledge/i))) out.push(L('Cosmic Space Rock', ['Small', color(r.get(/space rock ledge/i))]));
      return out.concat(addons(r, 'cosmic'));
    },
    '4603780091': r => { // UFO Glow-in-the-Dark enclosure: fixed colors (Nov 24)
      const e = door(r.get(/^enclosure (size|type)/i)), sub = /substrate/i.test(r.get(/floor type/i));
      const out = [enclosure(e), L('Cosmic Background Insert', [fit(e)]), L('UFO Hide', ['Small', 'Stardust Purple']), L('Cosmic Wall Climb', [piece(e), 'GITD Green']),
        L('Cosmic Cloud Ledge', ['Small', 'Translucent']), L('Cosmic Space Rock', ['Small', 'Space Grey'])]; // cloud ledge is Translucent on the UFO enclosures unless the buyer picks Silk White (Frankie, Dec 21, on Shopify #1106)
      if (sub) out.push(L('Space Rock Wrap (for Substrate)', [fit(e), 'Space Grey']), L('Substrate + Moss'));
      else out.push(L('Checkered Wavy Floor', [fit(e), 'Lavender + GITD Green']), L('Space Rock Wrap (for Floor)', [fit(e), 'Space Grey']));
      return out.concat(addons(r, 'cosmic'));
    },
    '4549184286': r => { // UFO enclosure, buyer picks colors
      const e = door(r.get(/^enclosure (size|type)/i)), sub = /substrate/i.test(r.get(/floor type/i)), ufo = color(r.get(/ufo hide/i));
      // No background panel and no floor wrap on this listing; it includes two faux plants (Frankie, Dec 9).
      const out = [enclosure(e), L('UFO Hide', ['Small', ufo]), L('Cosmic Wall Climb', [piece(e), color(r.get(/climbing wall/i))]), L('Faux Plant', [], { qty: 2 })];
      // Cloud ledge: Translucent unless Silk White is picked (Frankie, Dec 21). No choice on the order is Translucent.
      const cl = r.get(/^cloud ledge/i); if (!cl || !isNo(cl)) out.push(L('Cosmic Cloud Ledge', ['Small', color(cl) || 'Translucent']));
      if (!isNo(r.get(/space rock ledge/i))) out.push(L('Cosmic Space Rock', ['Small', color(r.get(/space rock ledge/i))]));
      if (!sub) out.push(L('Checkered Wavy Floor', [fit(e), ufo + ' + GITD Green'], O('Floor colors: one entry used the UFO color + GITD Green; the Nov 20 rule says Lavender + GITD Green')));
      else out.push(L('Substrate + Moss'));
      return out.concat(addons(r, 'cosmic'));
    },
    '4598085197': r => { // Whimsical Celestial enclosure
      const e = door(r.get(/^enclosure (size|type)/i)), sub = /substrate/i.test(r.get(/floor type/i));
      const out = [enclosure(e), L('Celestial Back Panel Insert', [fit(e)]), L('Celestial Cloud Hide', ['Small']), L('Celestial Cloud Ledge Set', ['Small']), L('Celestial Tree', ['Small'])];
      if (sub) out.push(L('Celestial Cloud Wrap (Substrate)', [fit(e)]), L('Substrate + Moss'));
      else out.push(L('Celestial Floor Insert', [fit(e)]), L('Celestial Cloud Wrap (Floor)', [fit(e)]));
      // Every Celestial enclosure ships with both bats: sitting goes on the cloud hide, sleeping on the cloud ledge (Frankie, Dec 8).
      out.push(L('Celestial Bat Figure Sitting', ['Small']), L('Celestial Bat Figure Sleeping', ['Small']));
      return out.concat(addons(r, 'celestial'));
    },
    '4572357506': r => { // Snow Monster enclosure
      const e = door(r.get(/^enclosure (size|type)/i)), sub = /substrate/i.test(r.get(/floor type/i));
      // The listing includes 1 magnetic background (Frankie, Dec 9, and the listing description). Its color follows the Yeti's (Dec 1).
      const yc = color(r.get(/hide\b.*\bcolor/i)); // Etsy "Hide Color"; Shopify "Hide + Floor Wrap Color"
      const out = [enclosure(e), L('Yeti Hide', ['Small', yc]), L('Snow Ledge Set', ['Small', 'White']), L('Mountain Climb', [piece(e)]), L('Yeti Background Insert', [fit(e), yc])];
      out.push(sub ? L('Substrate + Moss') : L('Snow Floor', [fit(e), 'White']));
      // A Snow Monster enclosure always needs the wrap (Frankie, Dec 16). Its color follows the Yeti's (Dec 1); Taro Purple when none is given (Dec 14).
      out.push(L('Yeti Snow Floor Wrap', [fit(e), yc || 'Taro Purple']));
      return out.concat(addons(r));
    },
    '4580016174': r => { // Christmas enclosure, from the listing description, confirmed by Frankie Dec 9
      const e = door(r.get(/^enclosure (size|type)/i)), sub = /substrate/i.test(r.get(/floor type/i));
      const out = [enclosure(e), L('Stocking Hide', ['Small']), L('Christmas Tree Climb', [piece(e)]), L('Snow Window Ledge', ['Small']), L('Fireplace Ledge', ['Small'])];
      out.push(sub ? L('Substrate + Moss') : L('Checkered Floor', [fit(e), 'White + Red'])); // white base, red top; plain White, not White Silk, unless specified (Frankie, Dec 9)
      out.push(L('Faux Plant')); // the mistletoe is entered as a faux plant (Frankie, Dec 9)
      return out.concat(addons(r));
    },
    // The new woodland full enclosure on Etsy (Frankie, Dec 17, with its included list). Same pieces as the Shopify Whimsical Woodland kit; its size option is "Enclosure Type".
    '4631169129': r => SHOPIFY.find(x => x[1] === 'Whimsical Woodland')[2](r),
    '4556836183': r => { // Woodland enclosure, from the listing description and Frankie, Dec 9
      const e = door(r.get(/^enclosure (size|type)/i)), sub = /substrate/i.test(r.get(/floor type/i));
      // Branch climb defaults to Coffee Brown and the log ledge set matches it.
      const out = [enclosure(e), L('Acorn Hide'), L('Branch Climb', [piece(e), 'Coffee Brown']), L('Log Ledge Set', ['Small', 'Coffee Brown']), L('Mushroom Ledge', ['Red + White']), L('Faux Plant')];
      out.push(sub ? L('Substrate + Moss') : L('Checkered Floor', [fit(e), 'Bone White + Dark Green']));
      return out.concat(addons(r, 'woodland'));
    },
    '4621439265': r => { // Bigfoot enclosure, from the listing description and Frankie, Dec 16
      const e = door(r.get(/^enclosure (size|type)/i));
      // A Bigfoot tree always needs the mushroom accessories printed, so they are their own line (Frankie, Dec 16).
      // The listing includes substrate and moss on every order (no floor menu). It ships with a hanging plant, entered as a faux plant
      // line (Frankie, Dec 16: "yes hanging plant on jimmie and the advent calendar"); the listing's description does not name it.
      return [enclosure(e), L('Bigfoot Hide', [piece(e)]), L('Bigfoot Tree Tower', [piece(e)]), L('Bigfoot Mushroom Accessories', [piece(e)]), L('Branch Perch', [piece(e), 'Mocha']),
        L('Bigfoot Background Insert', [fit(e)]), L('Bigfoot Wrap Insert', [fit(e)]), L('Substrate + Moss'), L('Faux Plant')].concat(addons(r, 'bigfoot'));
    },
    '4611362565': () => [ // Advent Calendar
      L('Bowl Feeder', ['Small', 'Sage Green']), L('Dried Substrate - 10g'), L('Mini Starter Kit', ['Small']), L('Moss Basket + Sphagnum Moss 10g'),
      L('Puffy Cloud Ledge Set', ['Small', 'Powder Blue']), L('Scalloped Ledge Set', ['Taro Purple']), L('Spiral Climb', ['Small']), L('Spood Society Ornament'),
      L('Tweezers'),
      // Advent colors (Frankie, Dec 8): stocking hide Mint Green, mini branch Mocha, mushroom hide Pink.
      L('Stocking Hide - Advent', ['Mint Green']), L('Mini Branch Perch', ['Mocha']), L('Mushroom Hide', ['Small', 'Pink']),
      L('Faux Plant')], // the Day 10 hanging plant is a line, made by hand (Frankie, Dec 16)
    // No entered example yet: read from the listing's own words.
    '4586087735': r => [L('Bat Ledge Set', ['Small', color(r.get(/bat (ledge )?color/i))], G())],
    '4608667693': r => [L('Mushroom Ledge', [[color(r.get(/top color/i)), color(r.get(/stem color/i))].filter(Boolean).join(' + ')], G())],
    '4552502185': r => { const c = climb(r); return [L('Haunted Web Climb', [c.size, 'Black'], { note: c.note })]; }, // "4552502185 is for a haunted climb" (Frankie, Dec 16)
    '4568208787': r => [L('Yeti Hide', ['Small', color(r.get(/hide color/i))], G())],
    '4609347440': single('Snow Window Ledge', ['Small'], G()),
    '4609335147': single('Fireplace Ledge', ['Small'], G()),
    '4547797938': single('Cathedral Window Ledge', ['Small', 'Black'], G()),
    '4563324981': r => [L('Cauldron Hide', [color(r.get(/(potion|cauldron hide) color/i))], G('From one entry in Production'))],
    '4634875605': r => [L('Mushroom Hide', ['Small', color(r.get(/top color/i))], G('From one entry in Production'))],
    // Frankie, Dec 30, on Etsy 4297721352 and Shopify #1114: "this is for a printed sling enclosure with color options for one color".
    // Frankie, Dec 30, later: "lets call it a sling pod. it comes with 1 silk cocoon hide."
    // One printed Sling Pod in the chosen Base Color and one Silk Cocoon Hide; with no color on the sale an owner decides.
    '4646630550': r => { const c = color(r.get(/base color|^color/i)); return c ? [L('Sling Pod', [c]), L('Silk Cocoon Hide')] : null; }
  };

  // Shopify sales carry no listing id: a rule is found by the product's title. A complete enclosure with no size on the order
  // (a Shop app order can arrive with no options) is for a person, not a default.
  const sized = fn => r => r.get(/^enclosure/i) ? fn(r) : null;
  const SHOPIFY = [
    // Whimsical Woodland: the pieces Frankie gave on Dec 9, with the listing's substrate and moss. Entered this way on #1105 (Dec 16).
    // The site dropped "Acrylic" and "Kit" from its enclosure titles in December ("Whimsical Woodland Jumping Spider Enclosure", "Bigfoot Jumping Spider Enclosure", ...).
    // A full enclosure is matched with or without "Kit"; a title that goes on ("... Enclosure Accessory Set") is not one.
    [/^whimsical woodland .*enclosure(\s+kit\b|\s*$)/i, 'Whimsical Woodland', sized(r => { const e = door(r.get(/^enclosure/i));
      return [enclosure(e), L('Hanging Acorn Hide'), L('Woodland Tree Climb', [piece(e)]), L('Mushroom Ledge', ['Red + White'], { qty: 2 }), L('Branch Climb', [piece(e), 'Mocha']),
        L('Woodland Background Insert', [fit(e)]), L('Woodland Floor Wrap', [fit(e)]), L('Squirrel Figure Set', ['Dove Grey']), L('Substrate + Moss')].concat(addons(r, 'woodland')); })],
    [/^bigfoot .*enclosure(\s+kit\b|\s*$)/i, 'Bigfoot', sized(r => LISTINGS['4621439265'](r))],
    [/advent calendar/i, 'Advent Calendar', r => LISTINGS['4611362565'](r)],
    // The rest reuse the rule of the same product on Etsy (pieces confirmed there); only the option names differ. Added Dec 16 from the
    // Shopify orders since October and Kristen's notes on how they were entered. A product not listed here has no rule and waits in the box:
    // Woodland Whimsy kit (old or new set?), Woodland accessory kit (its listing includes a floor), Gothic and Haunted enclosure kits,
    // Galaxy set, terrain floor, gift items.
    // Both woodland sets are still sold; the listing says which (Frankie, Dec 16). "Woodland Whimsy" is the original Woodland set,
    // "Whimsical Woodland" is the new one.
    // Confirmed by Frankie Dec 16 ("thsi is the old style. it is an acorn hide and not a hanging acorn. log ledges. no squirrels") and the site listing.
    [/^woodland whimsy .*enclosure(\s+kit\b|\s*$)/i, 'Woodland', sized(r => LISTINGS['4556836183'](r))],
    // The Woodland accessory kit is an accessory bundle with no floor (Frankie, Dec 16: "we fixed that").
    [/^woodland jumping spider enclosure accessory kit/i, 'Woodland', r => LISTINGS['4555407223'](r)],
    // Gothic enclosure kit: the set's pieces plus enclosure and floor. The floor's second color follows the coffin color (Frankie, Dec 16).
    [/^pretty little crypt gothic jumping spider enclosure\s*$/i, 'Gothic', sized(r => { const e = door(r.get(/^enclosure/i)), cc = color(r.get(/coffin( hide)? color/i));
      if (!cc) return null;
      const out = [enclosure(e), L('Coffin Hide', [cc]), L('Cathedral Window Ledge', ['Small', 'Black']), L('Gothic Web Climb', [piece(e), 'Black'])];
      out.push(/substrate/i.test(r.get(/floor type/i)) ? L('Substrate + Moss') : L('Checkered Floor', [fit(e), 'Black + ' + cc]));
      out.push(L('Faux Plant', [], { qty: 2 })); // the site listing: "2 magnetic faux plants"
      return out.concat(addons(r)); })],
    // Haunted Halloween kit, from the site listing (checked Dec 16): ghost hide, web climb, 2 bat ledges, 2 black plants,
    // black & white checkered floor, orange or pink pumpkin.
    [/^haunted halloween .*enclosure(\s+kit\b|\s*$)/i, 'Haunted', sized(r => { const e = door(r.get(/^enclosure/i)), pc = color(r.get(/pumpkin/i));
      if (!pc) return null;
      const out = [enclosure(e), L('Ghost Hide'), L('Haunted Web Climb', [piece(e), 'Black']), L('Bat Ledge Set', ['Small', 'Black']), L('Pumpkin Ledge', [pc])];
      out.push(/substrate/i.test(r.get(/floor type/i)) ? L('Substrate + Moss') : L('Checkered Floor', [fit(e), 'Black + White']));
      out.push(L('Faux Plant', [], { qty: 2 }));
      return out.concat(addons(r)); })],
    [/^whimsical celestial bat/i, 'Celestial Bat', sized(r => LISTINGS['4598085197'](r))],
    [/^ufo glow-in-the-dark .*enclosure/i, 'Cosmic', sized(r => LISTINGS['4603780091'](r))],
    [/^cosmic encounter .*ufo .*enclosure\s*$/i, 'Cosmic', sized(r => LISTINGS['4549184286'](r))],
    // "Snow Monster Jumping Spider Enclosure" (the site title since Dec 20, no "Kit") is the same product as Etsy 4572357506 (Frankie, Dec 20).
    // Its color option is "Hide + Floor Wrap Color".
    [/^snow monster .*enclosure(\s+kit\b|\s*$)/i, 'Yeti', sized(r => LISTINGS['4572357506'](r))],
    [/^cozy christmas .*enclosure(\s+kit\b|\s*$)/i, 'Christmas', sized(r => LISTINGS['4580016174'](r))],
    [/^pretty little crypt gothic .*accessory set/i, 'Gothic', r => LISTINGS['4545928285'](r)],
    [/^haunted jumping spider enclosure (decor|accessory) set/i, 'Haunted', r => LISTINGS['4549278976'](r)],
    [/^abominable adventure/i, 'Yeti', r => LISTINGS['4566386113'](r)],
    [/^cosmic encounter jumping spider enclosure (decor|accessory) set/i, 'Cosmic', r => r.get(/ufo hide/i) ? LISTINGS['4544043767'](r) : null],
    [/^christmas jumping spider enclosure accessory set/i, 'Christmas', r => LISTINGS['4579159503'](r)],
    [/^jumping spider magnetic space themed ledges/i, 'Cosmic', r => [L('Cosmic Cloud Ledge', ['Small', color(r.get(/^cloud ledge/i))], G('From entries in Production')), L('Cosmic Space Rock', ['Small', color(r.get(/space rock ledge/i))], G('From entries in Production'))]],
    [/^cosmic climbing wall/i, 'Cosmic', r => LISTINGS['4547791011'](r)],
    [/^jumping spider magnetic ufo hide/i, 'Cosmic', r => LISTINGS['4547759093'](r)],
    [/^jumping spider magnetic moon hide/i, 'Galaxy', r => r.get(/moon color/i) ? LISTINGS['4547226088'](r) : null],
    [/^jumping spider magnetic ghost hide/i, 'Haunted', r => LISTINGS['4552496316'](r)],
    [/^jumping spider bat ledges/i, 'Haunted', r => LISTINGS['4586087735'](r)],
    [/^jumping spider magnetic cauldron hide/i, 'Haunted', r => r.get(/cauldron hide color/i) ? LISTINGS['4563324981'](r) : null],
    [/^jumping spider spiderweb climbing wall/i, 'Haunted', r => LISTINGS['4552502185'](r)],
    [/^jumping spider gothic cathedral window ledge/i, 'Gothic', r => LISTINGS['4547797938'](r)],
    [/^christmas stocking hide/i, 'Christmas', r => LISTINGS['4609320626'](r)],
    [/^christmas tree climbing wall/i, 'Christmas', r => LISTINGS['4609338742'](r)],
    [/^fireplace ledge/i, 'Christmas', r => LISTINGS['4609335147'](r)],
    [/^snow window ledge/i, 'Christmas', r => LISTINGS['4609347440'](r)],
    // Frankie, Dec 27, on Shopify #1108: "these are for the mushroom hide". One Small hide in the chosen top color.
    [/^whimsical mushroom hide/i, '', r => { const c = color(r.get(/mushroom top color|^color/i)); return c ? [L('Mushroom Hide', ['Small', c])] : null; }],
    [/^sling enclosure for jumping spider/i, '', r => LISTINGS['4646630550'](r)], // the same product as Etsy 4646630550 (Frankie, Dec 30)
    [/^natural jumping spider starter kit/i, 'Natural', r => LISTINGS['4547201464'](r)],
    [/floor insert - checkered\s*$/i, '', r => LISTINGS['4550724977'](r)],
    // Frankie, Dec 27, on Shopify #1108: "these are wavy checkered floors". Color 1 + Color 2; the typed measurement makes it Custom.
    [/floor insert - wavy checkers/i, '', floorListing('Checkered Wavy Floor', /^color 1/i, /^color 2/i)],
    [/floor insert - heart-shaped spiderweb/i, '', r => LISTINGS['4581048675'](r)],
    [/floor insert - starburst tile/i, '', r => LISTINGS['4581274479'](r)],
    [/floor insert - moon \+ stars/i, '', r => LISTINGS['4580056783'](r)]
  ];
  const shopify = tx => tx.l ? null : SHOPIFY.find(x => x[0].test(decode(tx.t))) || null;
  const COLL = {
    '4588577299': 'Natural', '4547201464': 'Natural', '4547226088': 'Galaxy', '4547785619': 'Galaxy', '4547783368': 'Galaxy', '4541733966': 'Galaxy',
    '4547759093': 'Cosmic', '4547791011': 'Cosmic', '4544043767': 'Cosmic', '4603780091': 'Cosmic', '4549184286': 'Cosmic',
    '4552496316': 'Haunted', '4549278976': 'Haunted', '4586087735': 'Haunted', '4552502185': 'Haunted', '4563324981': 'Haunted',
    '4609320626': 'Christmas', '4609338742': 'Christmas', '4579159503': 'Christmas', '4580016174': 'Christmas', '4609347440': 'Christmas', '4609335147': 'Christmas',
    '4580787812': 'Ocean', '4555407223': 'Woodland', '4556836183': 'Woodland', '4631169129': 'Whimsical Woodland', '4608667693': 'Woodland', '4545928285': 'Gothic', '4547797938': 'Gothic',
    '4566386113': 'Yeti', '4572357506': 'Yeti', '4568208787': 'Yeti', '4598085197': 'Celestial Bat', '4621439265': 'Bigfoot', '4611362565': 'Advent Calendar'
  };
  // the collection a sale item belongs to, or '' (floors and single pieces sold across collections have none)
  const collection = tx => { const sh = shopify(tx); return sh ? sh[1] : COLL[String(tx.l)] || ''; };

  // One sale item -> lines. tx = {t: title, l: Etsy listing id (none on Shopify), q: quantity, o: [[name, value], ...]}
  function readItem(tx) {
    const sh = shopify(tx), fn = LISTINGS[String(tx.l)] || (sh && sh[2]), r = reader(tx);
    CHECKS = [];
    let lines = fn ? fn(r) : null;
    if (lines && lines.length) {
      const check = CHECKS.concat(r.unused().map(([n, v]) => 'Option not read: ' + n + ': ' + v));
      if (check.length) lines[0] = Object.assign({}, lines[0], { check });
    }
    if (!lines) lines = [L(decode(tx.t).split('|')[0].trim() || 'Sale item', [], { flag: fn ? 'owner' : 'norule', why: fn ? 'The order has no options to read (size or colors)' : 'No rule for this listing yet', note: r.opts.map(o => o[0] + ': ' + o[1]).join(' · ') })];
    const q = +tx.q || 1;
    return lines.map(l => Object.assign(l, { qty: l.qty * q, text: show(l) }));
  }
  function readOrder(o) { return [].concat(...(o.tx || []).map(readItem)); }

  // Compare by words, so color order and bracket style do not count as a difference.
  // Made by hand per order: shown in the bin, never counted and never flagged as missing from the catalog.
  const HAND = /^(mystery bundle|substrate \+ moss|faux plant)/i;
  const isHand = t => HAND.test(String(t).trim());
  // A by-hand line is compared by its name alone, so a typed size in its words is not a difference.
  // On these floors the buyer picks a design color and a background color, named in that order (the listing's order), so "A + B" and "B + A" are different floors
  // and the order is kept when comparing. A plain Checkered Floor has no base, so its two colors compare in any order.
  const ORDERED = /^(starburst floor|moon \+ star floor|heart web floor)\b/i;
  const key = s => isHand(s) ? String(s).trim().match(HAND)[1].toLowerCase()
    : ORDERED.test(String(s).trim()) ? String(s).toLowerCase().replace(/\s+x\d+$/, '').replace(/[(),]/g, ' ').replace(/\s+/g, ' ').trim()
    : String(s).toLowerCase().replace(/\s+x\d+$/, '').replace(/[(),+]/g, ' ').split(/\s+/).filter(Boolean).sort().join(' ');
  function bag(lines) { const m = new Map(); for (const [t, q] of lines) m.set(key(t), (m.get(key(t)) || 0) + q); return m; }
  function compare(read, prod) { // read: lines from readOrder; prod: [{n, t, q}]
    const a = bag(read.map(l => [l.text, l.qty])), b = bag(prod.map(l => [l.n || l.t, l.q || 1]));
    const onlyRead = new Set(), onlyProd = new Set();
    for (const [k, q] of a) if ((b.get(k) || 0) !== q) onlyRead.add(k);
    for (const [k, q] of b) if ((a.get(k) || 0) !== q) onlyProd.add(k);
    return { same: !onlyRead.size && !onlyProd.size, onlyRead, onlyProd, key };
  }
  const api = { isHand, readItem, readOrder, compare, key, show, decode, collection, LISTINGS, VERSION: 'v34 · Dec 30' };
  if (typeof module !== 'undefined') module.exports = api; else root.SpoodRead = api;
})(typeof window !== 'undefined' ? window : globalThis);
