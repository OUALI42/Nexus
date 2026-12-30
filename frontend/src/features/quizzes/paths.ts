export const quizPaths = {
  play: (quizId: number) => `/qcm/${quizId}`,
  result: (attemptId: number) => `/qcm/tentatives/${attemptId}`,
};
