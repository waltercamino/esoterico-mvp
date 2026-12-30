import { orderImageUrl } from '../../shared/lib/orderImage'
import type { PalmLineAnalysis, PalmLineKey, PalmVisualAnalysis } from '../../shared/types/api'

const LINE_KEYS: PalmLineKey[] = ['heart', 'head', 'life']
const MIN_CONFIDENCE = 0.4

const LINE_META: Record<
  PalmLineKey,
  { label: string; color: string; description: string }
> = {
  heart: {
    label: 'Línea del corazón',
    color: '#C49A73',
    description: 'Pliegue superior que recorre la palma bajo los dedos.',
  },
  head: {
    label: 'Línea de la cabeza',
    color: '#3D4435',
    description: 'Pliegue medio que atraviesa el centro de la palma.',
  },
  life: {
    label: 'Línea de la vida',
    color: '#713F4C',
    description: 'Pliegue curvo que rodea la base del pulgar.',
  },
}

// Catmull-Rom → Bézier: convierte puntos imperfectos en una curva elegante
function smoothPath(points: { x: number; y: number }[]): string {
  if (points.length < 2) return ''
  if (points.length === 2) {
    return `M ${points[0].x},${points[0].y} L ${points[1].x},${points[1].y}`
  }
  let d = `M ${points[0].x},${points[0].y}`
  for (let i = 0; i < points.length - 1; i++) {
    const p0 = points[i === 0 ? 0 : i - 1]
    const p1 = points[i]
    const p2 = points[i + 1]
    const p3 = points[i + 2] ?? p2
    const c1x = p1.x + (p2.x - p0.x) / 6
    const c1y = p1.y + (p2.y - p0.y) / 6
    const c2x = p2.x - (p3.x - p1.x) / 6
    const c2y = p2.y - (p3.y - p1.y) / 6
    d += ` C ${c1x},${c1y} ${c2x},${c2y} ${p2.x},${p2.y}`
  }
  return d
}

function visibleLine(line: PalmLineAnalysis | undefined): line is PalmLineAnalysis {
  return Boolean(
    line &&
      line.detected &&
      typeof line.confidence === 'number' &&
      line.confidence >= MIN_CONFIDENCE &&
      Array.isArray(line.points) &&
      line.points.length >= 2,
  )
}

interface PalmVisualOverlayProps {
  orderId: string
  analysis: PalmVisualAnalysis
}

export function PalmVisualOverlay({ orderId, analysis }: PalmVisualOverlayProps) {
  const drawnLines = LINE_KEYS.flatMap((key) => {
    const line = analysis.lines?.[key]
    return visibleLine(line) ? [{ key, line }] : []
  })

  return (
    <section aria-labelledby="palm-visual-map" className="mb-10">
      <h2
        id="palm-visual-map"
        className="text-[0.65rem] font-semibold uppercase tracking-[0.28em] text-orathum-copper-deep/60"
      >
        Tu mapa en la palma
      </h2>
      <p className="mt-2 max-w-xl text-sm leading-6 text-orathum-graphite/60">
        Trazos detectados sobre tu fotografía original. Las líneas que no se identificaron con claridad permanecen sin marcar.
      </p>

      <figure className="mt-4">
        <div className="flex justify-center rounded-xl border border-orathum-stone bg-orathum-stone/20 p-3 sm:p-5">
          <div className="relative inline-block max-w-full leading-none">
            <img
              data-result-image
              src={orderImageUrl(orderId)}
              alt="Fotografía de tu palma con las líneas detectadas"
              crossOrigin="anonymous"
              className="block h-auto max-h-[28rem] w-auto max-w-full rounded-lg object-contain sm:max-h-[34rem]"
            />
            {drawnLines.length > 0 && (
              <svg
                viewBox="0 0 1 1"
                preserveAspectRatio="none"
                aria-hidden="true"
                className="pointer-events-none absolute inset-0 h-full w-full overflow-visible"
              >
                {drawnLines.map(({ key, line }) => (
                  <path
                    key={key}
                    d={smoothPath(line.points)}
                    fill="none"
                    stroke={LINE_META[key].color}
                    strokeWidth={3}
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    vectorEffect="non-scaling-stroke"
                    opacity={0.9}
                  />
                ))}
              </svg>
            )}
          </div>
        </div>

        <figcaption className="mt-4 grid gap-3 sm:grid-cols-3">
          {LINE_KEYS.map((key) => {
            const line = analysis.lines?.[key]
            const visible = visibleLine(line) ? line : null
            const meta = LINE_META[key]
            return (
              <div
                key={key}
                data-line-status={visible ? 'visible' : 'unidentified'}
                className={`rounded-xl border px-4 py-3 ${
                  visible
                    ? 'border-orathum-stone bg-orathum-stone/25'
                    : 'border-orathum-stone/50 bg-orathum-stone/10'
                }`}
              >
                <div className="flex items-center gap-2">
                  <span
                    aria-hidden="true"
                    className="h-2.5 w-2.5 shrink-0 rounded-full"
                    style={{
                      backgroundColor: visible ? meta.color : 'rgba(61, 68, 53, 0.22)',
                    }}
                  />
                  <p
                    className={`text-[0.6rem] font-semibold uppercase tracking-[0.17em] ${
                      visible ? 'text-orathum-copper-deep' : 'text-orathum-graphite/45'
                    }`}
                  >
                    {meta.label}
                  </p>
                </div>
                <p
                  className={`mt-2 text-sm leading-6 ${
                    visible ? 'text-orathum-graphite/75' : 'text-orathum-graphite/45'
                  }`}
                >
                  {visible
                    ? visible.note?.trim() || meta.description
                    : 'No identificada con seguridad'}
                </p>
                {visible && (
                  <p className="mt-1 text-[0.65rem] leading-5 text-orathum-graphite/45">
                    Confianza {Math.round(visible.confidence * 100)}%
                  </p>
                )}
              </div>
            )
          })}
        </figcaption>
      </figure>
    </section>
  )
}