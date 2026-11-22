// Sender interface for the sign-in code. A sender is { send({to, subject, text}) -> Promise<boolean> }.
// NOTHING is faked: with no sender configured, email sign-in answers 501 'email_unavailable' and the game says so.
//
// Supported bindings (owner picks ONE, docs/WEB_SIGNIN_SETUP.md section 5):
//   MAIL_API_URL + MAIL_API_KEY + MAIL_FROM   a transactional HTTP API that accepts JSON {from, to, subject, text} with
//                                             "Authorization: Bearer <key>" (Resend's POST /emails has exactly this shape; verify the
//                                             provider's current free tier and that your sending domain has SPF/DKIM before use).
//   MAIL (a Cloudflare `send_email` binding)  only sends to addresses VERIFIED in Email Routing, so it cannot mail arbitrary players:
//                                             useful for the owner's own test, not for production.
// Tests inject env.MAIL_SENDER = { send() } directly.
export function getSender(env) {
  if (env.MAIL_SENDER && typeof env.MAIL_SENDER.send === 'function') return env.MAIL_SENDER;
  if (env.MAIL_API_URL && env.MAIL_API_KEY && env.MAIL_FROM) {
    return {
      async send({ to, subject, text }) {
        const r = await fetch(env.MAIL_API_URL, { method: 'POST', headers: { 'content-type': 'application/json', authorization: 'Bearer ' + env.MAIL_API_KEY }, body: JSON.stringify({ from: env.MAIL_FROM, to: [to], subject, text }) });
        return r.ok;
      },
    };
  }
  return null;
}
export const hasSender = (env) => !!getSender(env);
