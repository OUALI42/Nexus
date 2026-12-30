export function remainingLabel(remaining: number, limit: number): string {
  if (remaining === 0) {
    return `Tu as utilisé tes ${limit} générations d'aujourd'hui. Le compteur se réinitialise à minuit.`;
  }
  const word = remaining === 1 ? "génération" : "générations";
  return `Il te reste ${remaining} ${word} aujourd'hui (sur ${limit}).`;
}
