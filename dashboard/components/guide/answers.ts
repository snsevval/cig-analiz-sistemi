// Rehberde kullanıcının verdiği cevaplar (ör. konumu nasıl seçeceği).
// Görevler hangi adımın gösterileceğine buna bakarak karar verir.
export type Answers = Record<string, string>

let current: Answers = {}

export const answers = (): Answers => current
export const setAnswers = (a: Answers) => { current = a }
