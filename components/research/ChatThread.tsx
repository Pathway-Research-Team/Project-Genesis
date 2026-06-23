'use client'

import type { Verdict } from '@/types/research'
import UserMessage from './UserMessage'
import JobMessage from './JobMessage'

/**
 * A single rendered turn in the thread. A turn is either the user's question or a job
 * (which renders a <VerdictCard>). Kept as a tagged union so the thread never has to guess.
 */
export type ThreadMessage =
  | { id: string; role: 'user'; text: string }
  | { id: string; role: 'job'; verdict: Verdict }

/**
 * ChatThread — renders the ordered list of messages. Presentational glue only; it owns no
 * job state and constructs no verdicts. Numbers can only appear via JobMessage -> VerdictCard.
 */
export default function ChatThread({ messages }: { messages: ThreadMessage[] }) {
  if (messages.length === 0) {
    return (
      <div className="flex h-full flex-col items-center justify-center px-6 text-center">
        <p className="text-sm text-zinc-500">
          Ask the research desk to test a strategy. Every question is captured as intake and
          marked
          <span className="mx-1 font-mono text-zinc-400">NOT YET TESTED</span>
          until the audit runs.
        </p>
      </div>
    )
  }

  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-5 px-5 py-8">
      {messages.map((message) =>
        message.role === 'user' ? (
          <UserMessage key={message.id} text={message.text} />
        ) : (
          <JobMessage key={message.id} verdict={message.verdict} />
        )
      )}
    </div>
  )
}
