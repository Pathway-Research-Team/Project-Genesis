/**
 * UserMessage — purely presentational. Renders the user's question.
 *
 * Note (honesty law): user messages are free text by design — they are the question, never a
 * result. No number is ever synthesized here; numbers only ever live inside <VerdictCard>.
 */
export default function UserMessage({ text }: { text: string }) {
  return (
    <div className="flex justify-end">
      <p className="max-w-[82%] whitespace-pre-wrap rounded-lg border border-white/10 bg-white/[0.04] px-4 py-2.5 text-sm leading-relaxed text-zinc-100">
        {text}
      </p>
    </div>
  )
}
