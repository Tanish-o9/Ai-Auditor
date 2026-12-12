import crypto from "crypto";
import NextAuth from "next-auth";
import GitHub from "next-auth/providers/github";

function signApiToken(sub: string, email?: string | null): string {
  const secret = process.env.AUTH_SECRET ?? "dev-insecure-secret-change-me";
  const header = Buffer.from(JSON.stringify({ alg: "HS256", typ: "JWT" })).toString("base64url");
  const exp = Math.floor(Date.now() / 1000) + 3600;
  const body = Buffer.from(JSON.stringify({ sub, email: email ?? null, exp })).toString("base64url");
  const sig = crypto.createHmac("sha256", secret).update(`${header}.${body}`).digest("base64url");
  return `${header}.${body}.${sig}`;
}

export const { handlers, auth, signIn, signOut } = NextAuth({
  secret: process.env.AUTH_SECRET ?? "dev-insecure-secret-change-me",
  trustHost: true,
  providers: [
    GitHub({
      clientId: process.env.AUTH_GITHUB_ID ?? "configure-github-client-id",
      clientSecret: process.env.AUTH_GITHUB_SECRET ?? "configure-github-client-secret",
      authorization: { params: { scope: "read:user user:email" } },
    }),
  ],
  callbacks: {
    jwt({ token, account }) {
      if (account?.providerAccountId) {
        token.githubId = account.providerAccountId;
      }
      return token;
    },
    session({ session, token }) {
      const sub = String(token.githubId ?? token.sub ?? "");
      return {
        ...session,
        apiToken: sub ? signApiToken(sub, session.user?.email) : undefined,
      };
    },
  },
});
