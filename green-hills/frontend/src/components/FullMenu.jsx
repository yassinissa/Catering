import { useId, useState } from 'react'
import { useLang } from '../lib/i18n.jsx'
import { fetchMenu } from '../lib/api.js'
import { asset } from '../lib/content.jsx'
import { formatPrice } from '../lib/price.js'

/** Every Japanese & Chinese dish. Fetched when the visitor opens it, so the long list never slows the page down. */
export default function FullMenu() {
  const { t, L, lang } = useLang()
  const m = t.menus
  const uid = useId()
  const [status, setStatus] = useState('closed') // closed | loading | open | error
  const [categories, setCategories] = useState([])
  const [active, setActive] = useState(null)
  const [query, setQuery] = useState('')

  const open = async () => {
    setStatus('loading')
    const data = await fetchMenu()
    if (!data?.categories?.length) { setStatus('error'); return }
    setCategories(data.categories)
    setActive(data.categories[0].id)
    setStatus('open')
  }

  const q = query.trim().toLowerCase()
  const shown = q
    ? categories
      .map((c) => ({ ...c, dishes: c.dishes.filter((d) => d.name.en.toLowerCase().includes(q) || d.name.ar.includes(q)) }))
      .filter((c) => c.dishes.length)
    : categories.filter((c) => c.id === active)

  return (
    <div className="full-menu">
      <h3 className="h-display">{m.fullTitle}</h3>
      <p className="lead">{m.fullLead}</p>

      {status !== 'open' && (
        <button type="button" className="btn btn--ghost" onClick={open} disabled={status === 'loading'}>
          {status === 'loading' ? m.loading : m.fullOpen}
        </button>
      )}
      <p role="status" className="full-menu-status">
        {status === 'error' && m.loadError}
        {status === 'open' && q && !shown.length && m.noResults}
      </p>

      {status === 'open' && (
        <>
          <label className="sr-only" htmlFor={`${uid}-q`}>{m.search}</label>
          <input id={`${uid}-q`} type="search" className="menu-search" placeholder={m.search} value={query} onChange={(e) => setQuery(e.target.value)} dir="auto" />
          <div className="menu-cats" role="group" aria-label={m.fullTitle}>
            {categories.map((c) => (
              <button key={c.id} type="button" aria-pressed={!q && c.id === active} onClick={() => { setActive(c.id); setQuery('') }}>
                {L(c.name)}
              </button>
            ))}
          </div>
          {shown.map((c) => (
            <div key={c.id} className="dish-group">
              <h4>{L(c.name)}</h4>
              {/* dishes with a photo first, as cards; the others as a plain price list */}
              {[true, false].map((withPhoto) => {
                const dishes = c.dishes.filter((d) => Boolean(d.image) === withPhoto)
                return dishes.length > 0 && (
                  <ul key={String(withPhoto)} className={withPhoto ? 'dish-cards' : 'dishes'}>
                    {dishes.map((d) => (
                      <li key={d.id}>
                        {withPhoto && <img src={asset(d.image)} alt="" loading="lazy" width="900" height="815" />}
                        <span>{L(d.name)}</span>
                        {d.price && <b>{formatPrice(d.price, m.currency, lang)}</b>}
                      </li>
                    ))}
                  </ul>
                )
              })}
            </div>
          ))}
        </>
      )}
    </div>
  )
}
