// MOCK DATA: placeholder until the backend serves live Swiggy MCP results
// (Food: search_restaurants / get_restaurant_menu, Instamart: search_products).
// The UI only depends on this shape, so the MCP adapter just has to return it.
window.MOCK = {
  addresses: [
    { id: "hostel", label: "Hostel", line: "Hall 4, Room 212, Campus Road, Kharagpur" },
    { id: "lab", label: "Dept. Lab", line: "Main Building, Room 105, Kharagpur" },
  ],
  banners: [
    { title: "FLAT ₹125 OFF", sub: "On your first 3 orders", bg: "linear-gradient(120deg,#ffe9d6,#ffc48f)" },
    { title: "Meals under ₹149", sub: "Hostel-friendly prices", bg: "linear-gradient(120deg,#e3f6ec,#b5e8cf)" },
    { title: "Free delivery", sub: "On orders above ₹199", bg: "linear-gradient(120deg,#e8e6ff,#c9c3ff)" },
  ],
  dishes: [
    // Normal-mode cravings. Sick-friendly picks (khichdi, soup, curd rice) belong to Mom Mode only.
    ["Biryani", "🍗"], ["Pizza", "🍕"], ["Burger", "🍔"], ["North Indian", "🍛"], ["Chinese", "🍜"], ["Rolls", "🌯"],
    ["Momos", "🥟"], ["Dosa", "🫓"], ["Paratha", "🫓"], ["Shawarma", "🥙"], ["Cake", "🍰"], ["Ice Cream", "🍨"],
  ],
  restaurants: [
    { id: "r1", name: "Annapurna Bhojanalaya", emoji: "🍛", rating: 4.5, ratings: "2.1K+", eta: 22, cost2: 200, cuisines: "North Indian, Home style", area: "Campus Gate", km: 1.2, offer: "ITEMS AT ₹129", pureVeg: true, menu: [
      { id: "r1i1", section: "Recommended", name: "Moong Dal Khichdi", price: 149, veg: true, best: true, emoji: "🍛", desc: "Rice and yellow moong dal cooked soft with ghee and a little cumin." },
      { id: "r1i2", section: "Recommended", name: "Dal Rice", price: 129, veg: true, emoji: "🍚", desc: "Plain arhar dal with steamed rice." },
      { id: "r1i3", section: "Recommended", name: "Veg Pulao", price: 159, veg: true, emoji: "🍚", desc: "Basmati rice with mixed vegetables and whole spices." },
      { id: "r1i4", section: "Thalis", name: "Mini Thali", price: 179, veg: true, best: true, emoji: "🍱", desc: "Dal, sabzi, 2 roti, rice, salad." },
      { id: "r1i5", section: "Thalis", name: "Deluxe Thali", price: 239, veg: true, emoji: "🍱", desc: "Paneer, dal makhani, 3 roti, jeera rice, raita, sweet." },
      { id: "r1i6", section: "Beverages", name: "Masala Chaas", price: 39, veg: true, emoji: "🥛", desc: "Spiced buttermilk." },
    ]},
    { id: "r2", name: "Madras Cafe", emoji: "🥟", rating: 4.3, ratings: "5K+", eta: 27, cost2: 180, cuisines: "South Indian, Tiffin", area: "Market Road", km: 2.0, offer: "FREE DELIVERY", pureVeg: true, menu: [
      { id: "r2i1", section: "Recommended", name: "Idli (2 pcs)", price: 59, veg: true, best: true, emoji: "🥟", desc: "Steamed rice cakes with sambar and coconut chutney." },
      { id: "r2i2", section: "Recommended", name: "Curd Rice", price: 109, veg: true, best: true, emoji: "🍚", desc: "Soft rice mixed with fresh curd, tempered with mustard and curry leaves." },
      { id: "r2i3", section: "Dosa", name: "Plain Dosa", price: 89, veg: true, emoji: "🫓", desc: "Crisp dosa with sambar and chutney." },
      { id: "r2i4", section: "Dosa", name: "Masala Dosa", price: 109, veg: true, emoji: "🫓", desc: "Dosa stuffed with potato masala." },
      { id: "r2i5", section: "Beverages", name: "Filter Coffee", price: 49, veg: true, emoji: "☕", desc: "Strong South Indian coffee." },
    ]},
    { id: "r3", name: "Soup Story", emoji: "🍲", rating: 4.2, ratings: "900+", eta: 32, cost2: 250, cuisines: "Soups, Healthy", area: "Tech Market", km: 2.6, offer: "₹75 OFF ABOVE ₹249", pureVeg: false, menu: [
      { id: "r3i1", section: "Recommended", name: "Tomato Soup", price: 99, veg: true, best: true, emoji: "🍅", desc: "Clear, light tomato soup." },
      { id: "r3i2", section: "Recommended", name: "Chicken Clear Soup", price: 139, veg: false, emoji: "🍲", desc: "Light chicken broth with vegetables." },
      { id: "r3i3", section: "Recommended", name: "Sweet Corn Soup", price: 109, veg: true, emoji: "🌽", desc: "Creamy sweet corn soup." },
      { id: "r3i4", section: "Bowls", name: "Veg Stew with Rice", price: 189, veg: true, emoji: "🥣", desc: "Coconut milk vegetable stew, steamed rice." },
    ]},
    { id: "r4", name: "Wok Express", emoji: "🍜", rating: 4.1, ratings: "3K+", eta: 34, cost2: 300, cuisines: "Chinese, Asian", area: "Tech Market", km: 2.6, offer: "40% OFF UPTO ₹80", pureVeg: false, menu: [
      { id: "r4i1", section: "Recommended", name: "Veg Hakka Noodles", price: 159, veg: true, best: true, emoji: "🍜", desc: "Wok-tossed noodles with vegetables." },
      { id: "r4i2", section: "Recommended", name: "Chilli Chicken", price: 219, veg: false, best: true, emoji: "🍗", desc: "Spicy Indo-Chinese chicken." },
      { id: "r4i3", section: "Rice", name: "Egg Fried Rice", price: 169, veg: false, emoji: "🍳", desc: "Fried rice with egg and spring onion." },
    ]},
    { id: "r5", name: "Biryani House", emoji: "🍗", rating: 4.4, ratings: "10K+", eta: 38, cost2: 350, cuisines: "Biryani, Mughlai", area: "Station Road", km: 3.4, offer: "₹100 OFF ABOVE ₹399", pureVeg: false, menu: [
      { id: "r5i1", section: "Recommended", name: "Chicken Dum Biryani", price: 279, veg: false, best: true, emoji: "🍗", desc: "Slow-cooked dum biryani with raita." },
      { id: "r5i2", section: "Recommended", name: "Veg Biryani", price: 219, veg: true, emoji: "🍚", desc: "Basmati rice with vegetables and spices." },
      { id: "r5i3", section: "Sides", name: "Raita", price: 49, veg: true, emoji: "🥣", desc: "Cucumber and onion raita." },
    ]},
    { id: "r6", name: "Fresh Bowl Co.", emoji: "🥗", rating: 3.9, ratings: "400+", eta: 25, cost2: 280, cuisines: "Salads, Juices", area: "Campus Gate", km: 1.3, offer: "", pureVeg: true, menu: [
      { id: "r6i1", section: "Recommended", name: "Fruit Bowl", price: 129, veg: true, best: true, emoji: "🍉", desc: "Seasonal cut fruits." },
      { id: "r6i2", section: "Recommended", name: "Fresh Lime Water", price: 59, veg: true, emoji: "🍋", desc: "Sweet or salted." },
      { id: "r6i3", section: "Salads", name: "Sprouts Salad", price: 119, veg: true, emoji: "🥗", desc: "Moong sprouts, onion, tomato, lemon." },
    ]},
  ],
  instamart: [
    { id: "p1", cat: "Health", name: "ORS Electrolyte Drink, Orange", qty: "200 ml", price: 35, emoji: "🧃" },
    { id: "p2", cat: "Health", name: "Electrolyte Powder Sachets", qty: "Pack of 5", price: 110, emoji: "🧂" },
    { id: "p3", cat: "Health", name: "Digital Thermometer", qty: "1 unit", price: 199, emoji: "🌡️" },
    { id: "p4", cat: "Personal care", name: "Facial Tissues", qty: "100 pulls", price: 85, emoji: "🧻" },
    { id: "p5", cat: "Fruits", name: "Banana, Robusta", qty: "6 pcs", price: 48, emoji: "🍌" },
    { id: "p6", cat: "Fruits", name: "Tender Coconut Water", qty: "1 pc", price: 60, emoji: "🥥" },
    { id: "p7", cat: "Fruits", name: "Apple, Shimla", qty: "4 pcs", price: 140, emoji: "🍎" },
    { id: "p8", cat: "Snacks", name: "Glucose Biscuits", qty: "250 g", price: 30, emoji: "🍪" },
  ],
  coupons: [
    { code: "WELCOME50", desc: "Flat ₹50 off on orders above ₹199", min: 199, off: 50 },
    { code: "CAMPUS20", desc: "20% off up to ₹80 on orders above ₹149", min: 149, pct: 20, cap: 80 },
    { code: "FEAST60", desc: "60% off up to ₹120 on orders above ₹249", min: 249, pct: 60, cap: 120 },
  ],
};
