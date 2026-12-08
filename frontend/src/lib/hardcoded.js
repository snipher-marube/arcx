// Finds user-visible English written straight into a component's template, so all
// child- and teacher-facing words come from src/locales via t() (lib/i18n.js).
// Checks text between tags and the attributes people read or hear: aria-label,
// title, placeholder, alt, label. Text in <script> isn't checked: route it through
// t() by hand (the key coverage test checks those keys exist).
import { parse } from 'vue/compiler-sfc'

// Vue's template node types (@vue/compiler-core NodeTypes), which compiler-sfc doesn't export.
const NodeTypes = { ELEMENT: 1, TEXT: 2, INTERPOLATION: 5, ATTRIBUTE: 6, DIRECTIVE: 7 }

const READ_ATTRS = new Set(['aria-label', 'title', 'placeholder', 'alt', 'label'])
// The app's name and the currency sign read the same in every language.
const NOT_WORDS = /\b(ARCx?|KSh)\b/g
const hasWords = (text) => /[A-Za-z]{2,}/.test(text.replace(NOT_WORDS, ''))

export function hardcodedText(source) {
  const template = parse(source).descriptor.template?.ast
  const found = []
  const walk = (node) => {
    if (node.type === NodeTypes.TEXT && hasWords(node.content)) found.push(node.content.trim())
    if (node.type === NodeTypes.ELEMENT) {
      for (const prop of node.props) {
        if (prop.type === NodeTypes.ATTRIBUTE && READ_ATTRS.has(prop.name) && hasWords(prop.value?.content ?? ''))
          found.push(`${prop.name}="${prop.value.content}"`)
        // Literal English inside a binding, e.g. :aria-label="`Question: ${q}`"
        if (prop.type === NodeTypes.DIRECTIVE && prop.name === 'bind' && READ_ATTRS.has(prop.arg?.content) && /['"`][^'"`]*[A-Za-z]{2,}/.test(prop.exp?.content ?? '') && !/\bt\(/.test(prop.exp.content))
          found.push(`:${prop.arg.content}="${prop.exp.content}"`)
      }
    }
    if (node.type === NodeTypes.INTERPOLATION && /['"`][^'"`]*\b[A-Za-z]{2,}\b[^'"`]*['"`]/.test(node.content.content) && !/\bt\(/.test(node.content.content))
      found.push(`{{ ${node.content.content.trim()} }}`)
    for (const child of node.children ?? []) walk(child)
  }
  if (template) walk(template)
  return found
}
