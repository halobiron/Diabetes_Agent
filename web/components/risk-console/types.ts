import type { PatientInput } from "@/types/healthcare";

export type PatientFieldChange = <K extends keyof PatientInput>(
  key: K,
  value: PatientInput[K],
) => void;
