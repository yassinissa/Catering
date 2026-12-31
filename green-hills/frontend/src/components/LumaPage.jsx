import { useCallback, useEffect, useRef, useState } from 'react'
import { AlertCircle, Banknote, Check, Instagram, MessageCircle, Minus, Plus } from 'lucide-react'
import { useLang } from '../lib/i18n.jsx'
import { asset } from '../lib/content.jsx'
import { LUMA } from '../content/luma.js'

const BASE = import.meta.env.BASE_URL
const API = import.meta.env.VITE_API_URL || ''
const LOGO = `${BASE}media/brands/luma.jpg`
const INSTAGRAM = 'https://www.instagram.com/luma.kwt'
const EMPTY = { delivery_date: '', area: '', address: '', full_name: '', phone: '', notes: '', consent: false, website: '' }

// Money is counted in fils (whole numbers) so totals never pick up rounding errors
const fils = (kwd) => Math.round(Number(kwd) * 1000)
const kwd = (f) => (f / 1000).toFixed(3)

function Field({ name, label, opt, error, hint, children }) {
  return (
    <div className={`field${error ? ' has-error' : ''}`}>
      <label className="field-label" htmlFor={`l-${name}`}>{label}{opt && <span className="opt">· {opt}</span>}</label>
      {hint && <p className="field-hint" id={`l-${name}-hint`}>{hint}</p>}
      {children}
      <FieldError name={name} error={error} />
    </div>
  )
}

function FieldError({ name, error }) {
  return error ? <p className="field-error" id={`l-${name}-err`}><AlertCircle size={15} aria-hidden="true" />{error}</p> : null
}

function ItemCard({ item, qty, setQty, t, L }) {
  return (
    <article className="luma-box">
      <div className="luma-photo">
        <img src={asset(item.image)} alt={L(item.name)} loading="lazy" />
      </div>
      <div className="luma-box-body">
        <h3>{L(item.name)}</h3>
        {L(item.size) && <p className="luma-size">{L(item.size)}</p>}
        {L(item.allergens) && <p className="luma-allergens"><b>{t.allergens}:</b> {L(item.allergens)}</p>}
        <div className="luma-box-foot">
          <strong>{item.price} {t.kwd}</strong>
          {qty === 0 ? (
            <button type="button" className="btn btn--dark btn--sm" disabled={!item.ready} title={item.ready ? undefined : t.notReady} onClick={() => setQty(1)} aria-label={`${t.add} ${L(item.name)}`}>
              <Plus size={17} aria-hidden="true" />{t.add}
            </button>
          ) : (
            <div className="luma-qty" role="group" aria-label={L(item.name)}>
              <button type="button" onClick={() => setQty(qty - 1)} aria-label={t.less}><Minus size={17} aria-hidden="true" /></button>
              <output aria-live="polite">{qty}</output>
              <button type="button" onClick={() => setQty(Math.min(100, qty + 1))} aria-label={t.more}><Plus size={17} aria-hidden="true" /></button>
            </div>
          )}
        </div>
      </div>
    </article>
  )
}

function OrderArea({ offer, reload, t, L, lang }) {
  const [cart, setCart] = useState({})
  const [f, setF] = useState(EMPTY)
  const [errors, setErrors] = useState({})
  const [alert, setAlert] = useState('')
  const [sending, setSending] = useState(false)
  const [done, setDone] = useState(null)
  const doneRef = useRef(null)

  useEffect(() => { doneRef.current?.focus() }, [done])

  const set = (name, value) => { setF((p) => ({ ...p, [name]: value })); setErrors((p) => ({ ...p, [name]: undefined })) }
  const lines = offer.items.filter((b) => b.ready && cart[b.id] > 0).map((b) => ({ ...b, qty: cart[b.id] }))
  const count = lines.reduce((n, b) => n + b.qty, 0)
  const over = (d) => ['cake', 'drink'].find((c) => d[c] !== null && lines.reduce((n, b) => n + (b.category === c ? b.qty : 0), 0) > d[c])
  const dayNote = (d) => [d.cake <= 10 && t.left(d.cake), d.drink === 0 && t.noDrinks].filter(Boolean).join(', ')
  const area = offer.areas.find((a) => String(a.id) === f.area)
  const day = offer.dates.find((d) => d.date === f.delivery_date)
  const total = lines.reduce((n, b) => n + fils(b.price) * b.qty, 0) + (area ? fils(area.fee) : 0)
  const fmtDay = (iso) => new Intl.DateTimeFormat(lang === 'ar' ? 'ar-KW-u-nu-latn' : 'en-GB', { weekday: 'long', day: 'numeric', month: 'long' }).format(new Date(`${iso}T12:00:00`))

  const showErrors = (e) => {
    setErrors(e)
    const first = ['items', 'delivery_date', 'area', 'address', 'full_name', 'phone', 'consent'].find((k) => e[k])
    if (first) document.getElementById(`l-${first}`)?.focus()
  }

  const submit = async (ev) => {
    ev.preventDefault()
    if (sending) return
    setAlert('')
    const e = {}
    if (!count) e.items = t.err.items
    if (!day) e.delivery_date = t.err.delivery_date
    else if (over(day)) e.delivery_date = t.err.capacity(day[over(day)], over(day))
    if (!area) e.area = t.err.area
    if (!f.address.trim()) e.address = t.err.address
    if (f.full_name.trim().length < 2) e.full_name = t.err.full_name
    if (!/^[24569]\d{7}$/.test(f.phone)) e.phone = t.err.phone
    if (!f.consent) e.consent = t.err.consent
    if (Object.keys(e).length) return showErrors(e)

    setSending(true)
    try {
      const res = await fetch(`${API}/api/luma/orders/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ...f, area: area.id, phone: `+965${f.phone}`, language: lang, total: kwd(total),
          items: lines.map((b) => ({ item: b.id, quantity: b.qty })),
        }),
      })
      const data = await res.json()
      if (res.ok) return setDone(data)
      if (data.code === 'fields') {
        showErrors(Object.fromEntries(Object.keys(data.errors).map((k) => [k, t.err[k] || t.err.fields])))
        setAlert(t.err.fields)
      } else if (data.code === 'capacity') setAlert(t.err.capacity(data.left, data.category))
      else setAlert(t.err[data.code] || t.err.network)
      if (res.status === 409 || data.code === 'items') reload()
    } catch {
      setAlert(t.err.network)
    } finally {
      setSending(false)
    }
  }

  if (done) {
    return (
      <div className="wrap">
        <div className="form-card luma-done">
          <div className="done" ref={doneRef} tabIndex={-1} role="status">
            <span className="done-mark"><Check size={40} aria-hidden="true" /></span>
            <h3>{t.done}</h3>
            <p>{t.doneText}</p>
            <div className="done-ref"><small>{t.ref}</small><b>{done.reference}</b></div>
            <p><strong>{t.total}: {done.total} {t.kwd}</strong></p>
          </div>
        </div>
      </div>
    )
  }

  const input = (name, extra = {}) => ({
    id: `l-${name}`, value: f[name], onChange: (e) => set(name, e.target.value), 'aria-invalid': !!errors[name],
    'aria-describedby': errors[name] ? `l-${name}-err` : undefined, ...extra,
  })

  return (
    <form className="wrap" onSubmit={submit} noValidate>
      <h2 id="l-items" tabIndex={-1} className="h-display h2 luma-h2">{t.menu}</h2>
      <FieldError name="items" error={errors.items} />
      {[['cake', t.cakes], ['drink', t.drinks]].map(([category, title]) => {
        const items = offer.items.filter((b) => b.category === category)
        return items.length > 0 && (
          <section key={category} aria-label={title}>
            <h3 className="luma-sub">{title}</h3>
            <div className={`luma-grid luma-grid--${category}s`}>
              {items.map((b) => (
                <ItemCard key={b.id} item={b} qty={cart[b.id] || 0} t={t} L={L}
                  setQty={(n) => { setCart((c) => ({ ...c, [b.id]: n })); setErrors((p) => ({ ...p, items: undefined })) }} />
              ))}
            </div>
          </section>
        )
      })}

      <div className="luma-checkout">
        <div className="form-step">
          <h2 className="h-display luma-h3">{t.details}</h2>
          <div className="field-row field-row--2">
            <Field name="delivery_date" label={t.date} error={errors.delivery_date}>
              <select className="select" {...input('delivery_date')}>
                <option value="">{offer.dates.length ? t.pickDate : t.noDates}</option>
                {offer.dates.map((d) => <option key={d.date} value={d.date}>{fmtDay(d.date)}{dayNote(d) && ` (${dayNote(d)})`}</option>)}
              </select>
            </Field>
            <Field name="area" label={t.area} error={errors.area}>
              <select className="select" {...input('area')}>
                <option value="">{t.pickArea}</option>
                {offer.areas.map((a) => <option key={a.id} value={a.id}>{L(a.name)} · {fils(a.fee) ? `${a.fee} ${t.kwd}` : t.free}</option>)}
              </select>
            </Field>
          </div>
          {L(offer.window) && <p className="field-hint">{t.window}: {L(offer.window)}</p>}
          <Field name="address" label={t.address} hint={t.addressHint} error={errors.address}>
            <input className="input" maxLength={250} autoComplete="street-address" {...input('address')} />
          </Field>
          <div className="field-row field-row--2">
            <Field name="full_name" label={t.name} error={errors.full_name}>
              <input className="input" maxLength={120} autoComplete="name" {...input('full_name')} />
            </Field>
            <Field name="phone" label={t.phone} error={errors.phone}>
              <div className="phone-input">
                <span className="prefix">+965</span>
                <input className="input" type="tel" inputMode="numeric" autoComplete="tel-national"
                  {...input('phone', { onChange: (e) => set('phone', e.target.value.replace(/[٠-٩]/g, (c) => '٠١٢٣٤٥٦٧٨٩'.indexOf(c)).replace(/\D/g, '').replace(/^965(?=\d{8})/, '').slice(0, 8)) })} />
              </div>
            </Field>
          </div>
          <Field name="notes" label={t.notes} opt={t.optional}>
            <textarea className="textarea" maxLength={500} {...input('notes')} />
          </Field>
          <div className="honeypot" aria-hidden="true">
            <label>Website<input tabIndex={-1} autoComplete="off" value={f.website} onChange={(e) => set('website', e.target.value)} /></label>
          </div>
        </div>

        <aside className="luma-summary" aria-label={t.summary}>
          <h2 className="h-display luma-h3">{t.summary}</h2>
          {count === 0 ? <p>{t.empty}</p> : (
            <ul>{lines.map((b) => <li key={b.id}><span>{b.qty} × {L(b.name)}</span><span>{kwd(fils(b.price) * b.qty)}</span></li>)}</ul>
          )}
          {area && <p className="luma-line"><span>{t.delivery}</span><span>{fils(area.fee) ? area.fee : t.free}</span></p>}
          <p className="luma-line luma-total"><span>{t.total}</span><span>{kwd(total)} {t.kwd}</span></p>
          <p className="luma-cash"><Banknote size={22} aria-hidden="true" /><span><b>{t.cash}</b><br />{t.cashText}</span></p>
          <div>
            <label className="check">
              <input id="l-consent" type="checkbox" checked={f.consent} onChange={(e) => set('consent', e.target.checked)}
                aria-describedby={errors.consent ? 'l-consent-err' : undefined} />
              {t.consent}
            </label>
            <FieldError name="consent" error={errors.consent} />
          </div>
          {alert && <p className="form-alert" role="alert" style={{ marginTop: 0 }}><AlertCircle size={18} aria-hidden="true" />{alert}</p>}
          <button type="submit" className="btn" disabled={sending || !offer.open}>{sending ? t.sending : t.submit}</button>
        </aside>
      </div>
    </form>
  )
}

export default function LumaPage() {
  const { lang, L, toggle, t: site } = useLang()
  const t = LUMA[lang]
  const [offer, setOffer] = useState(() => window.__LUMA_OFFER__ || null) // Django sends the offer with the page
  const [failed, setFailed] = useState(false)

  const load = useCallback(() => {
    setFailed(false)
    fetch(`${API}/api/luma/offer/`)
      .then((r) => { if (!r.ok) throw new Error('server'); return r.json() })
      .then(setOffer)
      .catch(() => setFailed(true))
  }, [])
  useEffect(() => { if (!window.__LUMA_OFFER__) load() }, [load])

  useEffect(() => {
    if (offer) document.title = `${lang === 'ar' ? 'لوما' : 'Luma'} · ${L(offer.title)}`
  }, [offer, lang, L])

  const showMenu = offer && (offer.open || offer.preview)
  return (
    <div className="luma" lang={lang}>
      <a className="skip-link" href="#main">{site.skip}</a>
      {offer?.preview && <p className="luma-preview">{t.preview}</p>}
      <header className="luma-hero ramadan">
        <div className="ramadan-pattern" aria-hidden="true" />
        <div className="wrap luma-bar">
          <a href="/">{t.home}</a>
          <button type="button" className="lang-btn" onClick={toggle} aria-label={site.langLabel} lang={lang === 'en' ? 'ar' : 'en'}>{site.lang}</button>
        </div>
        <div className="wrap luma-hero-in">
          <div>
            <span className="eyebrow">{t.eyebrow}</span>
            <h1 className="h-display">{offer ? L(offer.title) : t.eyebrow}</h1>
            {offer && L(offer.text) && <p className="lead">{L(offer.text)}</p>}
            <div className="hero-ctas">
              {showMenu && <a className="btn" href="#main">{t.cta}</a>}
              {offer?.whatsapp && <a className="btn btn--ghost" href={`https://wa.me/${offer.whatsapp}`} target="_blank" rel="noopener noreferrer"><MessageCircle size={18} aria-hidden="true" />{t.question}</a>}
            </div>
          </div>
          <img className="luma-mark" src={LOGO} alt="Luma" width="220" height="220" />
        </div>
      </header>
      <main id="main" className="light luma-main">
        {showMenu ? <OrderArea offer={offer} reload={load} t={t} L={L} lang={lang} /> : (
          <div className="wrap luma-soon" role="status">
            {!offer && !failed && <p>{t.loading}</p>}
            {!offer && failed && <><p>{t.loadError}</p><button type="button" className="btn btn--dark" onClick={load}>{t.retry}</button></>}
            {offer && (
              <>
                <h2 className="h-display h2">{t.soon}</h2>
                <p className="lead">{t.soonText}</p>
                <a className="btn btn--dark" href={INSTAGRAM} target="_blank" rel="noopener noreferrer"><Instagram size={18} aria-hidden="true" />{t.follow}</a>
              </>
            )}
          </div>
        )}
      </main>
    </div>
  )
}
