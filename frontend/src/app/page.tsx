const features = [
  {
    title: "Sentiment analysis",
    body: "Understand how customers feel across every conversation.",
  },
  {
    title: "Conversation summaries",
    body: "Turn long support threads into short, actionable briefs.",
  },
  {
    title: "Account health",
    body: "Spot at-risk accounts before they churn.",
  },
];

export default function Home() {
  return (
    <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col justify-center gap-12 px-6 py-24">
      <section className="flex flex-col gap-4">
        <p className="text-sm font-medium uppercase tracking-widest text-indigo-600">
          Customer Success Intelligence
        </p>
        <h1 className="text-5xl font-semibold tracking-tight">CustomerPulse AI</h1>
        <p className="max-w-xl text-lg text-zinc-600 dark:text-zinc-400">
          AI-powered insight into customer sentiment, conversations and account
          health, so your team can act before problems grow.
        </p>
      </section>

      <section className="grid gap-4 sm:grid-cols-3">
        {features.map((f) => (
          <div
            key={f.title}
            className="rounded-xl border border-zinc-200 p-5 dark:border-zinc-800"
          >
            <h2 className="font-medium">{f.title}</h2>
            <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">{f.body}</p>
          </div>
        ))}
      </section>

      <p className="text-sm text-zinc-500">Phase 1 foundation: features coming soon.</p>
    </main>
  );
}
