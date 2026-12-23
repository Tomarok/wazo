import type { ReactNode } from "react";
import { t } from "./i18n";
import { Icon } from "./Icon";

type Props = { title: string; detail?: string; children?: ReactNode };

/** Green header of the inner pages, with the way back to the home screen. */
export const Top = ({ title, detail, children }: Props) => (
  <header className="top">
    <a className="back" href="#home" aria-label={t("back")}><Icon name="back" /></a>
    <h1>{title}</h1>
    {detail && <span className="detail">{detail}</span>}
    {children}
  </header>
);
