import { useState, type FormEvent } from "react"
import {
  ArrowRight,
  Bookmark,
  CheckCircle2,
  Loader2,
  Lock,
  Sparkles,
} from "lucide-react"

import { supabase } from "@/lib/supabase"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Separator } from "@/components/ui/separator"

type ExperienceLevel = "junior" | "pleno" | "senior" | "lideranca"

interface FormErrors {
  name?: string
  email?: string
  acceptedTerms?: string
}

const EXPERIENCE_OPTIONS: { value: ExperienceLevel; label: string }[] = [
  { value: "junior", label: "Dev Júnior / Estudante" },
  { value: "pleno", label: "Dev Pleno" },
  { value: "senior", label: "Dev Sênior / Especialista" },
  { value: "lideranca", label: "Tech Lead / Arquitetura" },
]

export function RegistrationForm() {
  const [name, setName] = useState("")
  const [email, setEmail] = useState("")
  const [experience, setExperience] = useState<ExperienceLevel>("pleno")
  const [acceptedTerms, setAcceptedTerms] = useState(true)
  const [errors, setErrors] = useState<FormErrors>({})
  const [submitError, setSubmitError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [submittedEmail, setSubmittedEmail] = useState<string | null>(null)

  function validate(): FormErrors {
    const nextErrors: FormErrors = {}
    if (name.trim().length < 2) {
      nextErrors.name = "Informe seu nome completo."
    }
    const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
    if (!emailPattern.test(email.trim())) {
      nextErrors.email = "Informe um e-mail válido."
    }
    if (!acceptedTerms) {
      nextErrors.acceptedTerms =
        "Você precisa concordar para receber o link do eBook."
    }
    return nextErrors
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const validationErrors = validate()
    setErrors(validationErrors)
    setSubmitError(null)

    if (Object.keys(validationErrors).length > 0) {
      return
    }

    const normalizedEmail = email.trim().toLowerCase()
    setIsSubmitting(true)

    const { error } = await supabase.from("ebook_leads").insert({
      name: name.trim(),
      email: normalizedEmail,
      experience_level: experience,
      accepted_terms: acceptedTerms,
    })

    setIsSubmitting(false)

    if (error) {
      if (error.code === "23505") {
        setSubmitError("Este e-mail já está cadastrado na lista VIP.")
      } else {
        setSubmitError(
          "Não foi possível concluir seu cadastro agora. Tente novamente em instantes."
        )
      }
      return
    }

    setSubmittedEmail(normalizedEmail)
  }

  function handleReset() {
    setSubmittedEmail(null)
    setName("")
    setEmail("")
    setExperience("pleno")
    setAcceptedTerms(true)
    setErrors({})
    setSubmitError(null)
  }

  if (submittedEmail) {
    return (
      <div className="relative">
        <div
          aria-hidden="true"
          className="absolute -inset-0.5 rounded-2xl bg-gradient-to-br from-violet-500/40 via-indigo-500/20 to-cyan-500/35 blur-md"
        />
        <Card className="relative w-full border-violet-400/30 bg-[#0b0d1b]/95 shadow-2xl backdrop-blur-xl">
          <CardHeader>
            <div className="mb-2 flex size-12 items-center justify-center rounded-full border border-emerald-400/30 bg-emerald-500/15 text-emerald-400">
              <CheckCircle2 className="size-6" />
            </div>
            <CardTitle className="text-xl text-white">
              Cadastro confirmado!
            </CardTitle>
            <CardDescription className="text-slate-300">
              Você garantiu acesso antecipado ao lançamento do eBook.
            </CardDescription>
          </CardHeader>

          <CardContent className="space-y-4">
            <div className="rounded-lg border border-violet-400/20 bg-white/[0.03] p-4 text-sm">
              <p className="text-slate-400">
                Enviaremos o link de download e o capítulo bônus no dia do
                lançamento para:
              </p>
              <p className="mt-1 font-medium text-cyan-300">{submittedEmail}</p>
            </div>

            <ul className="space-y-2.5 text-sm text-slate-300">
              <li className="flex items-center gap-2">
                <CheckCircle2 className="size-4 shrink-0 text-emerald-400" />
                <span>
                  Checklist de revisão arquitetural para código gerado por IA
                </span>
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 className="size-4 shrink-0 text-emerald-400" />
                <span>
                  Desconto exclusivo de pré-venda para a edição completa
                </span>
              </li>
            </ul>
          </CardContent>

          <CardFooter>
            <Button
              type="button"
              variant="outline"
              className="w-full border-violet-400/30 bg-white/5 text-slate-100 hover:bg-violet-500/15 hover:text-white"
              onClick={handleReset}
            >
              Cadastrar outro e-mail
            </Button>
          </CardFooter>
        </Card>
      </div>
    )
  }

  return (
    <div className="relative">
      <div
        aria-hidden="true"
        className="absolute -inset-0.5 rounded-2xl bg-gradient-to-br from-violet-500/35 via-indigo-500/15 to-cyan-500/30 blur-md"
      />
      <Card className="relative w-full border-violet-400/25 bg-gradient-to-b from-[#121028]/95 via-[#0c0e1d]/95 to-[#090b16]/95 shadow-2xl backdrop-blur-xl">
        <CardHeader>
          <div className="mb-2 flex size-10 items-center justify-center rounded-full border border-violet-400/30 bg-violet-500/15 text-violet-300">
            <Bookmark className="size-4" />
          </div>
          <CardTitle className="text-xl text-white">
            Entre para a Lista VIP
          </CardTitle>
          <CardDescription className="text-slate-300/85">
            Garanta acesso em primeira mão com condições especiais no lançamento
            e receba bônus exclusivos no seu e-mail.
          </CardDescription>
          <CardAction>
            <Badge className="border border-violet-400/30 bg-violet-500/20 text-violet-200">
              <Sparkles className="size-3 text-violet-300" />
              VIP
            </Badge>
          </CardAction>
        </CardHeader>

        <CardContent>
          <form id="ebook-signup-form" onSubmit={handleSubmit} noValidate>
            <div className="flex flex-col gap-5">
              <div className="grid gap-2">
                <Label htmlFor="name" className="text-slate-200">
                  Nome completo
                </Label>
                <Input
                  id="name"
                  type="text"
                  placeholder="Ex.: Ana Clara Silva"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  aria-invalid={Boolean(errors.name)}
                  className="border-white/15 bg-white/[0.04] text-white placeholder:text-slate-500 focus-visible:border-violet-400 focus-visible:ring-violet-500/30"
                  required
                />
                {errors.name && (
                  <p className="text-xs text-rose-400">{errors.name}</p>
                )}
              </div>

              <div className="grid gap-2">
                <Label htmlFor="email" className="text-slate-200">
                  E-mail profissional
                </Label>
                <Input
                  id="email"
                  type="email"
                  placeholder="ana@empresa.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  aria-invalid={Boolean(errors.email)}
                  className="border-white/15 bg-white/[0.04] text-white placeholder:text-slate-500 focus-visible:border-violet-400 focus-visible:ring-violet-500/30"
                  required
                />
                {errors.email && (
                  <p className="text-xs text-rose-400">{errors.email}</p>
                )}
              </div>

              <div className="grid gap-2">
                <Label className="text-slate-200">
                  Momento atual na carreira
                </Label>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {EXPERIENCE_OPTIONS.map((option) => {
                    const isSelected = experience === option.value
                    return (
                      <button
                        key={option.value}
                        type="button"
                        onClick={() => setExperience(option.value)}
                        aria-pressed={isSelected}
                        className={`rounded-lg border px-3 py-2 text-left text-xs font-medium transition-all ${
                          isSelected
                            ? "border-violet-400/70 bg-violet-500/20 text-white shadow-[0_0_16px_-4px_rgba(139,92,246,0.5)]"
                            : "border-white/10 bg-white/[0.03] text-slate-300 hover:border-white/25 hover:bg-white/[0.06]"
                        }`}
                      >
                        {option.label}
                      </button>
                    )
                  })}
                </div>
              </div>

              <Separator className="bg-white/10" />

              <div className="space-y-1.5">
                <div className="flex items-start gap-3">
                  <Checkbox
                    id="terms"
                    checked={acceptedTerms}
                    onCheckedChange={(checked) =>
                      setAcceptedTerms(checked === true)
                    }
                    aria-invalid={Boolean(errors.acceptedTerms)}
                    className="border-white/25 data-[state=checked]:border-violet-500 data-[state=checked]:bg-violet-600 data-[state=checked]:text-white"
                  />
                  <Label
                    htmlFor="terms"
                    className="text-xs leading-relaxed font-normal text-slate-400"
                  >
                    Concordo em receber o aviso de lançamento do eBook e
                    materiais técnicos relacionados. Posso cancelar a qualquer
                    momento.
                  </Label>
                </div>
                {errors.acceptedTerms && (
                  <p className="text-xs text-rose-400">
                    {errors.acceptedTerms}
                  </p>
                )}
              </div>

              {submitError && (
                <div
                  role="alert"
                  className="rounded-md border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300"
                >
                  {submitError}
                </div>
              )}
            </div>
          </form>
        </CardContent>

        <CardFooter className="flex-col gap-3">
          <Button
            type="submit"
            form="ebook-signup-form"
            size="lg"
            className="w-full border border-violet-400/40 bg-gradient-to-r from-violet-600 via-indigo-600 to-cyan-600 text-white shadow-[0_10px_30px_-10px_rgba(124,58,237,0.7)] hover:brightness-110"
            disabled={isSubmitting}
          >
            {isSubmitting ? (
              <>
                <Loader2 className="size-4 animate-spin" />
                Reservando sua vaga...
              </>
            ) : (
              <>
                Quero receber no lançamento
                <ArrowRight className="size-4" />
              </>
            )}
          </Button>

          <p className="flex items-center justify-center gap-1.5 text-center text-xs text-slate-400">
            <Lock className="size-3.5 text-slate-400" />
            Seus dados estão protegidos. Zero spam.
          </p>
        </CardFooter>
      </Card>
    </div>
  )
}
