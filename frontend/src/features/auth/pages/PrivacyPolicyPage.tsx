import type { ReactNode } from "react";

import { PageHeader } from "@/shared/ui/PageHeader";

import { usePrivacyPolicy } from "../hooks";

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-3">
      <h2 className="text-xl font-bold">{title}</h2>
      {children}
    </section>
  );
}

export function PrivacyPolicyPage() {
  const { data } = usePrivacyPolicy();

  return (
    <>
      <PageHeader
        title="Politique de confidentialité"
        description={data ? `Version ${data.version}` : undefined}
      />

      <div className="flex flex-col gap-8 leading-relaxed [&_ul]:list-disc [&_ul]:pl-6">
        <Section title="Qui est responsable de tes données ?">
          <p>
            Nexus est une application de révision développée dans le cadre d'un
            projet de fin d'études par [ton nom]. Pour toute question sur tes
            données, écris à [adresse de contact].
          </p>
        </Section>

        <Section title="Quelles données sont collectées ?">
          <ul>
            <li>Ton adresse e-mail, pour te connecter et te contacter.</li>
            <li>
              Ton mot de passe, uniquement sous une forme chiffrée de façon
              irréversible : personne ne peut le lire, pas même nous.
            </li>
            <li>Ton nom d'utilisateur et ta filière.</li>
            <li>
              Les cours et documents que tu déposes, ainsi que les fiches et les
              QCM générés à partir d'eux.
            </li>
            <li>
              La date et la version de cette politique que tu as acceptée.
            </li>
          </ul>
          <p>
            Nous ne collectons que ce qui est nécessaire au fonctionnement de
            Nexus. Ton prénom et ton nom ne sont pas demandés à l'inscription.
          </p>
        </Section>

        <Section title="Pourquoi ces données sont-elles utilisées ?">
          <ul>
            <li>Créer et sécuriser ton compte.</li>
            <li>
              Générer des fiches de révision et des QCM à partir de tes
              documents, grâce à une intelligence artificielle.
            </li>
            <li>
              Suivre ta progression et t'envoyer les e-mails liés à ton compte.
            </li>
          </ul>
          <p>
            Tes données ne sont jamais vendues, ni utilisées à des fins
            publicitaires.
          </p>
        </Section>

        <Section title="Qui reçoit tes données ?">
          <p>
            Personne en dehors de Nexus. Le modèle d'intelligence artificielle
            qui génère tes fiches est installé sur nos propres serveurs : le
            contenu de tes cours n'est envoyé à aucun service extérieur. Nexus
            est hébergé en Union européenne par [hébergeur].
          </p>
          <p>
            Si nous passons un jour à un prestataire d'intelligence artificielle
            (par exemple Mistral AI, dont les serveurs sont situés dans l'Union
            européenne), cette politique sera mise à jour et la fenêtre de
            génération te l'indiquera avant chaque envoi.
          </p>
        </Section>

        <Section title="Fiches générées par l'IA">
          <p>
            Quand tu demandes une fiche, le texte du cours choisi est transmis
            au modèle d'intelligence artificielle, qui rédige la fiche.
          </p>
          <ul>
            <li>
              La fiche générée est rangée dans ton casier : tu peux la modifier
              ou la supprimer.
            </li>
            <li>
              Un suivi technique de chaque demande (date, état, cours concerné,
              taille de la demande) est conservé pour appliquer ta limite
              quotidienne de générations.
            </li>
            <li>Tes cours ne servent pas à entraîner le modèle.</li>
          </ul>
          <p>
            Une fiche générée peut contenir des erreurs ou des oublis :
            vérifie-la toujours avec ton cours.
          </p>
        </Section>

        <Section title="Combien de temps sont-elles conservées ?">
          <p>
            Tes données sont conservées tant que ton compte existe. Lorsque tu
            supprimes ton compte, toutes tes données, documents compris, sont
            effacées définitivement. Les liens de vérification d'adresse e-mail
            expirent au bout de 24 heures.
          </p>

          <p>
            Pour protéger les comptes contre les tentatives d'intrusion, les
            connexions et les échecs de connexion (adresse e-mail saisie,
            adresse IP, navigateur, date) sont enregistrés et conservés 30
            jours.
          </p>
        </Section>

        <Section title="Cookies">
          <p>
            Nexus utilise uniquement deux cookies strictement nécessaires : un
            cookie de session, pour te garder connecté, et un cookie de sécurité
            contre la falsification de requêtes. Aucun cookie de mesure
            d'audience ni de publicité n'est utilisé.
          </p>
        </Section>

        <Section title="Quels sont tes droits ?">
          <p>
            Tu peux à tout moment accéder à tes données, les corriger, les
            supprimer, en obtenir une copie ou t'opposer à leur traitement, en
            écrivant à [adresse de contact]. Si tu estimes que tes droits ne
            sont pas respectés, tu peux adresser une réclamation à la CNIL
            (cnil.fr).
          </p>
        </Section>
      </div>
    </>
  );
}
