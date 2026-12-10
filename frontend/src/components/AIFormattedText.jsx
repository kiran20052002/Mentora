function renderInlineText(text) {
  const parts = text.split(/(\*\*[^*]+\*\*)/g)
  return parts.map((part, index) => {
    if (part.startsWith('**') && part.endsWith('**')) {
      return <strong key={index}>{part.slice(2, -2)}</strong>
    }
    return <span key={index}>{part}</span>
  })
}

export function AIFormattedText({ text, className = '' }) {
  if (!text) return null

  const blocks = []
  let paragraph = []

  const flushParagraph = () => {
    if (!paragraph.length) return
    blocks.push({ type: 'paragraph', text: paragraph.join(' ') })
    paragraph = []
  }

  text
    .replace(/\r/g, '')
    .split('\n')
    .forEach((rawLine) => {
      const line = rawLine.trim()
      if (!line) {
        flushParagraph()
        return
      }

      const heading = line.match(/^#{1,3}\s*(.+)$/)
      const bullet = line.match(/^[-*]\s+(.+)$/)
      if (heading || bullet) {
        flushParagraph()
        blocks.push({
          type: heading ? 'heading' : 'bullet',
          text: (heading?.[1] || bullet?.[1] || '').replace(/\*\*/g, ''),
        })
        return
      }

      paragraph.push(line)
    })
  flushParagraph()

  const elements = []
  let bulletItems = []

  const flushBullets = () => {
    if (!bulletItems.length) return
    elements.push(
      <ul key={`bullets-${elements.length}`} className="ml-5 list-disc space-y-1 text-slate-700">
        {bulletItems.map((item, index) => (
          <li key={index}>{renderInlineText(item)}</li>
        ))}
      </ul>,
    )
    bulletItems = []
  }

  blocks.forEach((block) => {
    if (block.type === 'bullet') {
      bulletItems.push(block.text)
      return
    }

    flushBullets()
    if (block.type === 'heading') {
      elements.push(
        <h3 key={`heading-${elements.length}`} className="mt-3 text-sm font-semibold text-slate-900">
          {renderInlineText(block.text)}
        </h3>,
      )
    } else {
      elements.push(
        <p key={`paragraph-${elements.length}`} className="leading-6 text-slate-700">
          {renderInlineText(block.text)}
        </p>,
      )
    }
  })
  flushBullets()

  return <div className={`space-y-2 ${className}`}>{elements}</div>
}
