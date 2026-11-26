const BAR_COLORS = ['#438b61', '#6d9e75', '#82aab7', '#a89ac8', '#d1a36c', '#9aad74']
const numberFormat = new Intl.NumberFormat(undefined, { maximumFractionDigits: 3 })

function displayValue(value, unit) {
  return `${numberFormat.format(value)}${unit === '%' ? '%' : unit ? ` ${unit}` : ''}`
}

function BarChart({ visual }) {
  const maximum = Math.max(...visual.points.map((point) => point.value), 1)

  return (
    <section className="visual-card" aria-label={visual.title}>
      <h3 className="visual-title">{visual.title}</h3>
      <div className="bar-chart">
        {visual.points.map((point, index) => (
          <div className="bar-chart-row" key={`${point.label}-${index}`}>
            <div className="bar-chart-caption"><span>{point.label}</span><strong>{displayValue(point.value, visual.unit)}</strong></div>
            <div className="bar-chart-track"><div className="bar-chart-fill" style={{ width: `${(point.value / maximum) * 100}%`, backgroundColor: BAR_COLORS[index % BAR_COLORS.length] }} /></div>
          </div>
        ))}
      </div>
    </section>
  )
}

function LineChart({ visual }) {
  const width = 600
  const height = 220
  const left = 36
  const right = 20
  const top = 22
  const bottom = 186
  const maximum = Math.max(...visual.points.map((point) => point.value), 1)
  const coordinates = visual.points.map((point, index) => ({
    x: left + (index * (width - left - right)) / (visual.points.length - 1),
    y: bottom - (point.value / maximum) * (bottom - top),
  }))

  return (
    <section className="visual-card" aria-label={visual.title}>
      <h3 className="visual-title">{visual.title}</h3>
      <div className="line-chart-scroll">
        <svg className="line-chart-svg" viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`${visual.title}: ${visual.points.map((point) => `${point.label}, ${displayValue(point.value, visual.unit)}`).join('; ')}`}>
          <line x1={left} y1={bottom} x2={width - right} y2={bottom} stroke="#cfddd0" />
          <line x1={left} y1={top} x2={left} y2={bottom} stroke="#cfddd0" />
          <line x1={left} y1={top} x2={width - right} y2={top} stroke="#e4ece4" strokeDasharray="4 5" />
          <text x={left - 8} y={top + 4} textAnchor="end" className="line-chart-axis">{numberFormat.format(maximum)}</text>
          <text x={left - 8} y={bottom + 4} textAnchor="end" className="line-chart-axis">0</text>
          <polyline points={coordinates.map(({ x, y }) => `${x},${y}`).join(' ')} fill="none" stroke="#438b61" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
          {coordinates.map(({ x, y }, index) => <circle key={index} cx={x} cy={y} r="5" fill="#438b61" stroke="white" strokeWidth="2" />)}
        </svg>
      </div>
      <ol className="line-chart-values">
        {visual.points.map((point, index) => <li key={`${point.label}-${index}`}><span>{point.label}</span><strong>{displayValue(point.value, visual.unit)}</strong></li>)}
      </ol>
    </section>
  )
}

function TutorTable({ visual }) {
  return (
    <section className="visual-card" aria-label={visual.title}>
      <h3 className="visual-title">{visual.title}</h3>
      <div className="visual-table-scroll">
        <table className="visual-table">
          <thead><tr>{visual.columns.map((column, index) => <th key={index} scope="col">{column}</th>)}</tr></thead>
          <tbody>{visual.rows.map((row, rowIndex) => <tr key={rowIndex}>{row.map((cell, cellIndex) => <td key={cellIndex}>{cell}</td>)}</tr>)}</tbody>
        </table>
      </div>
    </section>
  )
}

export default function TutorVisualization({ visual }) {
  if (visual.type === 'bar_chart') return <BarChart visual={visual} />
  if (visual.type === 'line_chart') return <LineChart visual={visual} />
  if (visual.type === 'table') return <TutorTable visual={visual} />
  return null
}
