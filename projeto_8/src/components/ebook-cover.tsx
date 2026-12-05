import { Layers, Sparkles } from "lucide-react"
import { Badge } from "@/components/ui/badge"

export function EbookCover() {
  return (
    <div className="relative mx-auto w-full max-w-[290px] sm:mx-0">
      {/* Glow difuso roxo + ciano atrás da capa */}
      <div
        aria-hidden="true"
        className="absolute -inset-4 rounded-3xl bg-gradient-to-tr from-violet-600/35 via-indigo-500/20 to-cyan-500/30 blur-2xl"
      />

      {/* Estrutura do livro com lombada 3D */}
      <div className="relative flex aspect-[3/4] overflow-hidden rounded-xl border border-violet-400/30 bg-gradient-to-br from-[#1b1136] via-[#0e1024] to-[#080a16] shadow-[0_25px_60px_-15px_rgba(124,58,237,0.45)]">
        {/* Lombada lateral */}
        <div
          aria-hidden="true"
          className="flex w-7 shrink-0 flex-col items-center justify-between border-r border-white/10 bg-gradient-to-b from-violet-950/90 via-indigo-950/80 to-slate-950 py-5"
        >
          <span className="font-mono text-[8px] tracking-[0.25em] text-violet-300/70 [writing-mode:vertical-rl]">
            CODING ARCHITECTURE
          </span>
          <div className="size-2 rounded-full bg-cyan-400/70 shadow-[0_0_8px_rgba(34,211,238,0.8)]" />
        </div>

        {/* Capa principal */}
        <div className="relative flex flex-1 flex-col justify-between p-5 text-slate-50">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_top_right,rgba(139,92,246,0.28),transparent_55%),radial-gradient(circle_at_bottom_left,rgba(6,182,212,0.18),transparent_50%)]"
          />

          <div className="relative flex items-center justify-between">
            <Badge className="border border-violet-400/30 bg-violet-500/20 text-violet-200">
              <Sparkles className="size-3 text-violet-300" />
              eBook
            </Badge>
            <span className="font-mono text-[10px] tracking-widest text-cyan-300/80">
              ED. 2026
            </span>
          </div>

          <div className="relative space-y-3">
            <p className="font-mono text-[10px] font-medium tracking-[0.2em] text-cyan-300 uppercase">
              Arquitetura de Software
            </p>
            <h2 className="text-2xl leading-tight font-extrabold tracking-tight text-white">
              NA ERA DO{" "}
              <span className="bg-gradient-to-r from-violet-300 via-fuchsia-200 to-cyan-300 bg-clip-text text-transparent">
                VIBE CODE
              </span>
            </h2>
            <p className="text-[11px] leading-relaxed text-slate-300/85">
              Projetando sistemas escaláveis, resilientes e modulares na
              velocidade das ferramentas de IA generativa.
            </p>
          </div>

          <div className="relative flex items-center justify-between border-t border-white/10 pt-3.5 text-[10px] text-slate-300/80">
            <div>
              <span className="block text-[9px] tracking-wider text-slate-400 uppercase">
                Edição Digital
              </span>
              <span className="font-medium text-white">VibeCode Press</span>
            </div>
            <div className="flex size-8 items-center justify-center rounded-lg border border-violet-400/30 bg-violet-500/20 text-violet-200 shadow-inner">
              <Layers className="size-4" />
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
