type Props = {
  external: boolean;
  /** "ce cours" or "ces cours" */
  subject: string;
  /** "la fiche" or "le QCM" */
  result: string;
};

/** Says where the course goes before anything is sent (ADR-034). */
export function ProcessingNotice({ external, subject, result }: Props) {
  return (
    <p>
      {external
        ? `Le contenu de ${subject} sera envoyé à Mistral AI (hébergé en Europe) pour générer ${result}.`
        : `Le contenu de ${subject} est analysé par un modèle d'IA installé sur nos serveurs : il n'est envoyé à aucun service extérieur.`}
    </p>
  );
}
