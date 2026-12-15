export interface AuthFormState {
  fieldErrors: Record<string, string>;
  formError?: string;
  notice?: string;
  values?: Record<string, string>;
  requestId?: string;
}

export const initialAuthFormState: AuthFormState = { fieldErrors: {} };
