const ARABIC_DIGITS = '٠١٢٣٤٥٦٧٨٩'

export const localDigits = (value, lang) => (lang === 'ar' ? String(value).replace(/\d/g, (d) => ARABIC_DIGITS[d]) : String(value))

/** Kuwaiti dinars keep three decimals: 18.000 KD / ١٨٫٠٠٠ د.ك */
export function formatPrice(price, currency, lang) {
  const amount = lang === 'ar' ? localDigits(price, lang).replace('.', '٫') : price
  return `${amount} ${currency}`
}
