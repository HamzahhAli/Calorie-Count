/**
 * Placeholder art for foods without a product photo. USDA FoodData Central has
 * no images, so generic foods (e.g. "Bananas, raw") get an emoji picked from
 * their name, and anything unmatched gets its first letter.
 */
const EMOJI: [RegExp, string][] = [
  [/banana/, "🍌"],
  [/apple/, "🍎"],
  [/orange|clementine|mandarin|tangerine/, "🍊"],
  [/lemon|lime/, "🍋"],
  [/grape|raisin/, "🍇"],
  [/strawberr/, "🍓"],
  [/blueberr|berr/, "🫐"],
  [/watermelon|melon/, "🍉"],
  [/pineapple/, "🍍"],
  [/mango/, "🥭"],
  [/peach|apricot|nectarine/, "🍑"],
  [/pear\b|pears/, "🍐"],
  [/cherr/, "🍒"],
  [/kiwi/, "🥝"],
  [/coconut/, "🥥"],
  [/avocado|guacamole/, "🥑"],
  [/tomato/, "🍅"],
  [/potato|fries/, "🥔"],
  [/carrot/, "🥕"],
  [/corn\b|popcorn/, "🌽"],
  [/broccoli/, "🥦"],
  [/lettuce|spinach|kale|salad|greens|cabbage/, "🥬"],
  [/cucumber|pickle/, "🥒"],
  [/pepper/, "🫑"],
  [/onion|garlic/, "🧅"],
  [/mushroom/, "🍄"],
  [/peanut|almond|cashew|walnut|pecan|pistachio|\bnuts?\b/, "🥜"],
  [/bean|lentil|chickpea|hummus|edamame|tofu/, "🫘"],
  [/egg/, "🥚"],
  [/milk|yogurt|yoghurt|kefir/, "🥛"],
  [/cheese/, "🧀"],
  [/butter/, "🧈"],
  [/bread|toast|bagel|bun\b|roll/, "🍞"],
  [/croissant|pastry/, "🥐"],
  [/pancake|waffle/, "🥞"],
  [/rice/, "🍚"],
  [/pasta|spaghetti|noodle|macaroni|ramen/, "🍝"],
  [/pizza/, "🍕"],
  [/burger|hamburger/, "🍔"],
  [/sandwich|sub\b|wrap/, "🥪"],
  [/taco|burrito/, "🌮"],
  [/chicken|turkey|poultry/, "🍗"],
  [/beef|steak|pork|lamb|meat|ham\b|sausage|bacon/, "🥩"],
  [/salmon|tuna|fish|cod|tilapia|shrimp|prawn/, "🐟"],
  [/soup|stew|broth/, "🍲"],
  [/cereal|oat|granola|muesli/, "🥣"],
  [/cookie|biscuit/, "🍪"],
  [/cake|muffin|cupcake|brownie/, "🧁"],
  [/chocolate|candy/, "🍫"],
  [/ice cream|gelato/, "🍨"],
  [/donut|doughnut/, "🍩"],
  [/honey/, "🍯"],
  [/coffee|espresso|latte/, "☕"],
  [/tea\b/, "🍵"],
  [/juice|smoothie|soda|cola|drink|beverage/, "🧃"],
  [/beer/, "🍺"],
  [/wine/, "🍷"],
  [/water/, "💧"],
];

export function foodEmoji(name: string): string | null {
  const text = name.toLowerCase();
  for (const [pattern, emoji] of EMOJI) if (pattern.test(text)) return emoji;
  return null;
}

/** Fallback for foods that match nothing: the first letter of the name. */
export function foodInitial(name: string): string {
  const match = name.match(/[a-z0-9]/i);
  return match ? match[0].toUpperCase() : "?";
}
