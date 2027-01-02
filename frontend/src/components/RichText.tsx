import type { ReactNode } from 'react'

type FencePart = { type: 'text' | 'fence'; content: string }

function splitFences(text: string): FencePart[] {
  const parts: FencePart[] = []
  const pattern = /```([\s\S]*?)```/g
  let lastIndex = 0
  let match: RegExpExecArray | null = pattern.exec(text)
  while (match !== null) {
    if (match.index > lastIndex) {
      parts.push({ type: 'text', content: text.slice(lastIndex, match.index) })
    }
    let content = match[1] ?? ''
    // Bỏ tên ngôn ngữ ở dòng đầu của fence nếu có (vd ```python).
    content = content.replace(/^[A-Za-z0-9_+-]*\r?\n/, '')
    content = content.replace(/^\r?\n/, '').replace(/\r?\n$/, '')
    parts.push({ type: 'fence', content })
    lastIndex = match.index + match[0].length
    match = pattern.exec(text)
  }
  if (lastIndex < text.length) {
    parts.push({ type: 'text', content: text.slice(lastIndex) })
  }
  return parts
}

function renderInline(text: string, keyPrefix: string): ReactNode[] {
  const nodes: ReactNode[] = []
  const pattern = /`([^`]+)`/g
  let lastIndex = 0
  let match: RegExpExecArray | null = pattern.exec(text)
  while (match !== null) {
    if (match.index > lastIndex) {
      nodes.push(text.slice(lastIndex, match.index))
    }
    nodes.push(
      <code key={`${keyPrefix}-code-${match.index}`} className="rich-code">
        {match[1]}
      </code>,
    )
    lastIndex = match.index + match[0].length
    match = pattern.exec(text)
  }
  if (lastIndex < text.length) {
    nodes.push(text.slice(lastIndex))
  }
  return nodes
}

type RichTextProps = {
  text: string
}

/** Render text an toàn với inline code `...` và code fence ```...``` (không dùng HTML thô). */
export function RichText({ text }: RichTextProps) {
  if (!text) return null
  const nodes: ReactNode[] = []
  splitFences(text).forEach((part, index) => {
    if (part.type === 'fence') {
      nodes.push(
        <pre key={`fence-${index}`} className="rich-pre">
          <code>{part.content}</code>
        </pre>,
      )
      return
    }
    nodes.push(...renderInline(part.content, `text-${index}`))
  })
  return <>{nodes}</>
}
