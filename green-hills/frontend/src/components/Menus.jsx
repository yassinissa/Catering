import { useId, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { ArrowRight, ChevronDown } from 'lucide-react'
import { useLang } from '../lib/i18n.jsx'
import { useBooking } from '../lib/booking.jsx'
import { useContent } from '../lib/content.jsx'
import { formatPrice, localDigits } from '../lib/price.js'
import { rich } from '../lib/rich.jsx'
import FullMenu from './FullMenu.jsx'
import Reveal from './Reveal.jsx'

const EASE = [0.16, 1, 0.3, 1]
const GROUPS = ['live', 'wnr']

function Package({ p, open, onToggle }) {
  const { t, L, lang } = useLang()
  const { requestBooking } = useBooking()
  const m = t.menus
  const uid = useId()

  return (
    <li className={`package${open ? ' is-open' : ''}`}>
      <h3>
        <button type="button" className="package-row" id={`${uid}-btn`} aria-expanded={open} aria-controls={`${uid}-panel`} onClick={onToggle}>
          <span className="package-name">
            <b>{L(p.name)}</b>
            <span>{L(p.text)}</span>
          </span>
          <span className="package-price">
            {p.price ? (
              <>
                {p.group === 'live' && <small>{m.from}</small>}
                <b>{formatPrice(p.price, m.currency, lang)}</b>
                <small>{m.perGuest}</small>
              </>
            ) : <small>{m.onRequest}</small>}
          </span>
          <ChevronDown className="package-chevron" size={22} aria-hidden="true" />
        </button>
      </h3>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            id={`${uid}-panel`}
            role="region"
            aria-labelledby={`${uid}-btn`}
            className="package-panel"
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.45, ease: EASE }}
          >
            <div className="package-body">
              {p.image && <img className="package-img" src={p.image} alt={L(p.name)} loading="lazy" />}
              {p.photos.length > 0 && (
                <ul className="package-photos">
                  {p.photos.map((x) => (
                    <li key={x.name.en}>
                      <img src={x.image} alt="" loading="lazy" width="900" height="815" />
                      {L(x.name)}
                    </li>
                  ))}
                </ul>
              )}
              <div className="package-sections">
                {p.sections.map((s) => (
                  <div key={s.title.en} className="package-section">
                    <h4>{L(s.title)}</h4>
                    <ul>{L(s.items).map((item) => <li key={item}>{item}</li>)}</ul>
                  </div>
                ))}
              </div>
              <div className="package-foot">
                <p>
                  {m.quantities(localDigits(p.serves, lang))}
                  {p.minGuests ? ` ${m.minimum(localDigits(p.minGuests, lang))}` : ''}
                  {L(p.equipment) && <><br />{m.equipment}: {L(p.equipment)}</>}
                </p>
                <button
                  type="button"
                  className="btn"
                  onClick={() => requestBooking({
                    package: { id: p.id, name: p.name },
                    cuisine: p.cuisine,
                    service: p.group === 'live' ? 'live' : undefined,
                  })}
                >
                  {m.cta}
                  <ArrowRight className="btn-icon" size={18} aria-hidden="true" />
                </button>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </li>
  )
}

export default function Menus() {
  const { t, isRTL } = useLang()
  const { packages, hasFullMenu } = useContent()
  const m = t.menus
  const groups = GROUPS.filter((g) => packages.some((p) => p.group === g) || (g === 'wnr' && hasFullMenu))
  const [chosen, setChosen] = useState('live')
  const [openId, setOpenId] = useState(null)
  const tabs = useRef([])
  const uid = useId()

  if (!groups.length) return null // everything hidden in the admin: the section disappears

  const group = groups.includes(chosen) ? chosen : groups[0]
  const list = packages.filter((p) => p.group === group)

  const onKeyDown = (e, i) => {
    const step = { [isRTL ? 'ArrowLeft' : 'ArrowRight']: 1, [isRTL ? 'ArrowRight' : 'ArrowLeft']: -1 }[e.key]
    if (!step) return
    e.preventDefault()
    const n = (i + step + groups.length) % groups.length
    setChosen(groups[n])
    tabs.current[n]?.focus()
  }

  return (
    <section id="menus" className="section menus" aria-labelledby="menus-title">
      <div className="wrap">
        <div className="section-head section-head--split">
          <div>
            <Reveal><span className="eyebrow">{m.eyebrow}</span></Reveal>
            <Reveal delay={0.05}><h2 id="menus-title" className="h-display h2">{rich(m.title)}</h2></Reveal>
          </div>
          <Reveal delay={0.1}><p className="lead">{m.lead}</p></Reveal>
        </div>

        <div className="cuisine-tabs" role="tablist" aria-label={m.eyebrow}>
          {groups.map((g, i) => (
            <button
              key={g}
              ref={(el) => { tabs.current[i] = el }}
              type="button"
              role="tab"
              id={`${uid}-tab-${g}`}
              aria-selected={g === group}
              aria-controls={`${uid}-panel`}
              tabIndex={g === group ? 0 : -1}
              className="cuisine-tab"
              onClick={() => setChosen(g)}
              onKeyDown={(e) => onKeyDown(e, i)}
            >
              {g === group && <motion.span layoutId="menus-pill" className="tab-pill" transition={{ duration: 0.45, ease: EASE }} />}
              {m[g]}
            </button>
          ))}
        </div>

        <div role="tabpanel" id={`${uid}-panel`} aria-labelledby={`${uid}-tab-${group}`}>
          <p className="menus-note">{m[`${group}Note`]}</p>
          {list.length > 0 && (
            <ul className="packages">
              {list.map((p) => (
                <Package key={p.id} p={p} open={openId === p.id} onToggle={() => setOpenId(openId === p.id ? null : p.id)} />
              ))}
            </ul>
          )}
          {group === 'wnr' && hasFullMenu && <FullMenu />}
        </div>
      </div>
    </section>
  )
}
