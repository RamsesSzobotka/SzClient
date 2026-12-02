const apiUrl = import.meta.env.VITE_API_URL;

if (!apiUrl) {
  throw new Error(
    'Falta la variable VITE_API_URL. Configúrala en frontend/.env, por ejemplo: VITE_API_URL=http://localhost:8000',
  );
}

if (!URL.canParse(apiUrl)) {
  throw new Error(
    `La variable VITE_API_URL de frontend/.env no es una URL válida: "${apiUrl}"`,
  );
}

export const config = {
  apiUrl,
} as const;
