import {
  BookOpen,
  CheckCircle2,
  Cpu,
  GitBranch,
  Layers,
  ShieldCheck,
  Sparkles,
} from "lucide-react"

import { EbookCover } from "@/components/ebook-cover"
import { RegistrationForm } from "@/components/registration-form"
import { Badge } from "@/components/ui/badge"
import { Separator } from "@/components/ui/separator"

const CHAPTER_HIGHLIGHTS = [
  {
    icon: Cpu,
    accent: "violet",
    title: "Prompt Driven Architectures",
    description:
      "Desenho de sistemas com IA usando specs executáveis e contratos claros.",
  },
  {
    icon: Layers,
    accent: "cyan",
    title: "Agentes Autônomos de Código",
    description:
      "Fluxos de orquestração integrados sem perder coesão nem manutenibilidade.",
  },
  {
    icon: ShieldCheck,
    accent: "violet",
    title: "Segurança & Revisão Crítica",
    description:
      "Checklist prático contra alucinações, acoplamento oculto e falhas de RLS.",
  },
  {
    icon: GitBranch,
    accent: "cyan",
    title: "Evolução Sustentável",
    description:
      "Testes, observabilidade e refatoração contínua em alta velocidade.",
  },
] as const

export function App() {
  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden bg-[#06070f] text-slate-100">
      {/* Ambient glows no fundo */}
      <div
        aria-hidden="true"
        className="pointer-events-none fixed inset-0 overflow-hidden"
      >
        <div className="absolute -top-40 left-1/4 size-[520px] rounded-full bg-violet-600/15 blur-[140px]" />
        <div className="absolute top-1/3 -right-32 size-[460px] rounded-full bg-cyan-500/10 blur-[140px]" />
        <div className="absolute bottom-0 left-1/3 size-[420px] rounded-full bg-indigo-600/10 blur-[140px]" />
      </div>

      <header className="relative z-10 border-b border-white/10 bg-[#06070f]/75 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4 sm:px-6">
          <div className="flex items-center gap-2.5 font-semibold tracking-tight text-white">
            <div className="flex size-8 items-center justify-center rounded-lg border border-violet-500/30 bg-violet-500/15 text-violet-300">
              <BookOpen className="size-4" />
            </div>
            <span>VibeCode Press</span>
          </div>
          <Badge className="border border-cyan-400/30 bg-cyan-500/10 text-cyan-200">
            <Sparkles className="size-3 text-cyan-300" />
            Pré-lançamento • 2026
          </Badge>
        </div>
      </header>

      <main className="relative z-10 mx-auto flex w-full max-w-6xl flex-1 items-center px-4 py-10 sm:px-6 lg:py-16">
        <div className="grid w-full items-start gap-10 lg:grid-cols-12 lg:gap-12">
          <section className="space-y-8 lg:col-span-7">
            <div className="space-y-4">
              <Badge className="border border-violet-400/30 bg-violet-500/15 px-3 py-1 text-violet-200">
                Novo eBook Digital • Acesso Antecipado
              </Badge>

              <h1 className="text-3xl font-extrabold tracking-tight text-white sm:text-4xl lg:text-5xl">
                Arquitetura de Software na Era do{" "}
                <span className="bg-gradient-to-r from-violet-400 via-fuchsia-300 to-cyan-300 bg-clip-text text-transparent">
                  Vibe Code
                </span>
              </h1>

              <p className="max-w-2xl text-base leading-relaxed text-slate-300/90 sm:text-lg">
                A inteligência artificial transformou a escrita de código em
                pura velocidade. Aprenda como estruturar sistemas robustos,
                modulares e seguros no novo manual de sobrevivência do arquiteto
                moderno.
              </p>
            </div>

            <div className="grid items-center gap-8 sm:grid-cols-[auto_1fr]">
              <EbookCover />

              <div className="space-y-3">
                <h3 className="font-mono text-xs font-semibold tracking-widest text-violet-300 uppercase">
                  O que você vai dominar
                </h3>

                <div className="grid gap-3">
                  {CHAPTER_HIGHLIGHTS.map((item) => {
                    const Icon = item.icon
                    const isViolet = item.accent === "violet"
                    return (
                      <div
                        key={item.title}
                        className={`flex items-start gap-3 rounded-xl border bg-[#0c0f1d]/80 p-3.5 backdrop-blur-sm transition-colors ${
                          isViolet
                            ? "border-violet-500/20 hover:border-violet-400/40"
                            : "border-cyan-500/20 hover:border-cyan-400/40"
                        }`}
                      >
                        <div
                          className={`mt-0.5 flex size-9 shrink-0 items-center justify-center rounded-lg border ${
                            isViolet
                              ? "border-violet-500/30 bg-violet-500/15 text-violet-300"
                              : "border-cyan-500/30 bg-cyan-500/15 text-cyan-300"
                          }`}
                        >
                          <Icon className="size-4" />
                        </div>
                        <div className="space-y-0.5">
                          <p className="text-sm font-semibold text-white">
                            {item.title}
                          </p>
                          <p className="text-xs leading-relaxed text-slate-400">
                            {item.description}
                          </p>
                        </div>
                      </div>
                    )
                  })}
                </div>

                <div className="flex flex-wrap items-center gap-x-5 gap-y-2 pt-1 text-xs text-slate-300">
                  <span className="inline-flex items-center gap-1.5">
                    <CheckCircle2 className="size-3.5 text-emerald-400" />
                    PDF &amp; EPUB inclusos
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <CheckCircle2 className="size-3.5 text-emerald-400" />
                    Acesso a templates
                  </span>
                </div>
              </div>
            </div>
          </section>

          <aside className="lg:col-span-5 lg:sticky lg:top-8">
            <RegistrationForm />
          </aside>
        </div>
      </main>

      <footer className="relative z-10 mt-auto">
        <Separator className="bg-white/10" />
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-2 px-4 py-6 text-xs text-slate-400 sm:flex-row sm:px-6">
          <p>© 2026 VibeCode Press. Todos os direitos reservados.</p>
          <p>Lançamento oficial em breve • Formato PDF &amp; EPUB</p>
        </div>
      </footer>
    </div>
  )
}

export default App
