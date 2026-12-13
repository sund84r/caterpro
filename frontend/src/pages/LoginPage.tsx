import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { z } from "zod";
import { api } from "../api";
import { homeFor, pathAllowed, saveSession, useSession } from "../session";
import type { Role, SessionResponse } from "../types";
import { ErrorNote, Field } from "../ui";

const signInSchema = z.object({
  phone: z.string().trim().min(1, "Enter your mobile number."),
  password: z.string().min(1, "Enter a password.").max(80),
});

const registerSchema = z.object({
  name: z.string().trim().min(1, "Enter your name.").max(80),
  phone: z.string().regex(/^\d{10}$/, "Enter a 10-digit mobile number."),
  password: z.string().min(8, "Use at least 8 characters.").max(80),
});

type SignInValues = z.infer<typeof signInSchema>;
type RegisterValues = z.infer<typeof registerSchema>;

export default function LoginPage() {
  const session = useSession();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [mode, setMode] = useState<"sign-in" | "register">("sign-in");
  const [door, setDoor] = useState<"customer" | "admin">("customer");
  const [error, setError] = useState("");

  const signIn = useForm<SignInValues>({ resolver: zodResolver(signInSchema), defaultValues: { phone: "", password: "" } });
  const register = useForm<RegisterValues>({
    resolver: zodResolver(registerSchema),
    defaultValues: { name: "", phone: "", password: "" },
  });

  if (session) return <Navigate to={homeFor(session.role)} replace />;

  function go(role: Role) {
    const next = params.get("next") ?? "";
    navigate(pathAllowed(role, next) ? next : homeFor(role), { replace: true });
  }

  return (
    <section className="mx-auto max-w-md">
      <div className="ticket p-6 sm:p-8">
        <h1 className="font-display text-4xl">Sign in</h1>
        <p className="mt-2 text-sm leading-6 text-ink/75">
          Customers book events. Kitchen staff and admins use the Admin door. New customers can create an account here.
        </p>
        <div className="mt-5 grid grid-cols-2 gap-2">
          <button type="button" className={`chip ${mode === "sign-in" ? "chip-on" : ""}`} onClick={() => setMode("sign-in")}>
            Sign in
          </button>
          <button type="button" className={`chip ${mode === "register" ? "chip-on" : ""}`} onClick={() => setMode("register")}>
            Create account
          </button>
        </div>

        {mode === "sign-in" ? (
          <form
            className="mt-5 space-y-4"
            onSubmit={signIn.handleSubmit(async (values) => {
              setError("");
              try {
                const body = await api<SessionResponse>("/api/auth/login", {
                  method: "POST",
                  body: JSON.stringify({ ...values, role: door }),
                });
                saveSession({
                  token: body.token,
                  role: body.account.role,
                  name: body.account.name,
                  phone: body.account.phone,
                });
                go(body.account.role);
              } catch (caught) {
                setError(caught instanceof Error ? caught.message : "Sign-in failed.");
              }
            })}
          >
            <div className="grid grid-cols-2 gap-2">
              <button type="button" className={`chip ${door === "customer" ? "chip-on" : ""}`} onClick={() => setDoor("customer")}>
                Customer
              </button>
              <button type="button" className={`chip ${door === "admin" ? "chip-on" : ""}`} onClick={() => setDoor("admin")}>
                Admin
              </button>
            </div>
            <Field label="Mobile number" error={signIn.formState.errors.phone?.message}>
              <input className="input" autoComplete="username" {...signIn.register("phone")} />
            </Field>
            <Field label="Password" error={signIn.formState.errors.password?.message}>
              <input className="input" type="password" autoComplete="current-password" {...signIn.register("password")} />
            </Field>
            <ErrorNote>{error}</ErrorNote>
            <button className="btn w-full" type="submit" disabled={signIn.formState.isSubmitting}>
              {signIn.formState.isSubmitting ? "Signing in…" : "Sign in"}
            </button>
          </form>
        ) : (
          <form
            className="mt-5 space-y-4"
            onSubmit={register.handleSubmit(async (values) => {
              setError("");
              try {
                const body = await api<SessionResponse>("/api/auth/register", {
                  method: "POST",
                  body: JSON.stringify(values),
                });
                saveSession({
                  token: body.token,
                  role: body.account.role,
                  name: body.account.name,
                  phone: body.account.phone,
                });
                go(body.account.role);
              } catch (caught) {
                setError(caught instanceof Error ? caught.message : "Could not create the account.");
              }
            })}
          >
            <Field label="Name" error={register.formState.errors.name?.message}>
              <input className="input" autoComplete="name" {...register.register("name")} />
            </Field>
            <Field label="Mobile number" error={register.formState.errors.phone?.message}>
              <input className="input" inputMode="numeric" autoComplete="tel" {...register.register("phone")} />
            </Field>
            <Field label="Password" error={register.formState.errors.password?.message}>
              <input className="input" type="password" autoComplete="new-password" {...register.register("password")} />
            </Field>
            <ErrorNote>{error}</ErrorNote>
            <button className="btn w-full" type="submit" disabled={register.formState.isSubmitting}>
              {register.formState.isSubmitting ? "Creating…" : "Create customer account"}
            </button>
          </form>
        )}
      </div>
    </section>
  );
}
