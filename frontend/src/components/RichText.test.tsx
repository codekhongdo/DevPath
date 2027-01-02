import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { RichText } from './RichText'

describe('RichText', () => {
  it('render text thường và escape HTML thô', () => {
    const { container } = render(<RichText text={'<script>alert(1)</script> & <b>đậm</b>'} />)
    expect(container.querySelector('script')).toBeNull()
    expect(container.querySelector('b')).toBeNull()
    expect(container.textContent).toBe('<script>alert(1)</script> & <b>đậm</b>')
    expect(container.innerHTML).toContain('&lt;script&gt;')
  })

  it('đổi inline code `...` thành thẻ code', () => {
    const { container } = render(<RichText text={'Dùng `venv` và `<b>pip</b>` an toàn.'} />)
    const codes = container.querySelectorAll('code.rich-code')
    expect(codes.length).toBe(2)
    expect(codes[0]?.textContent).toBe('venv')
    expect(codes[1]?.textContent).toBe('<b>pip</b>')
    expect(container.querySelector('b')).toBeNull()
    expect(container.textContent).toBe('Dùng venv và <b>pip</b> an toàn.')
  })

  it('đổi code fence ```...``` thành pre > code và bỏ tên ngôn ngữ', () => {
    const { container } = render(
      <RichText text={'Đọc đoạn sau:\n```python\ndef f(x):\n    return x < 2\n```\nGiải thích.'} />,
    )
    const pre = container.querySelector('pre.rich-pre')
    const code = pre?.querySelector('code')
    expect(pre).toBeTruthy()
    expect(code?.textContent).toBe('def f(x):\n    return x < 2')
    expect(container.textContent).toContain('Đọc đoạn sau:')
    expect(container.textContent).toContain('Giải thích.')
    expect(container.textContent).not.toContain('python')
  })

  it('xử lý hỗn hợp inline code và code fence, giữ nguyên backtick lẻ', () => {
    const { container } = render(
      <RichText text={'`a` rồi\n```\nb\n```\nvà ` lẻ'} />,
    )
    expect(container.querySelectorAll('code.rich-code').length).toBe(1)
    expect(container.querySelector('pre.rich-pre code')?.textContent).toBe('b')
    expect(container.textContent).toContain('` lẻ')
  })
})
