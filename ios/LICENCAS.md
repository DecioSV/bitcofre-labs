# Licenças de terceiros — BitCofre LABS (iOS)

## SwiftArgon2 (Argon2id)

Dependência via Swift Package Manager, versão exata **1.0.4**:
https://github.com/mimiclone/argon2-swift.git — biblioteca Swift pura
do Argon2 (RFC 9106), usada somente para derivar a chave a partir das
três respostas. Licença **MIT**:

> Permission is hereby granted, free of charge, to any person obtaining
> a copy of this software and associated documentation files (the
> "Software"), to deal in the Software without restriction, including
> without limitation the rights to use, copy, modify, merge, publish,
> distribute, sublicense, and/or sell copies of the Software, and to
> permit persons to whom the Software is furnished to do so, subject
> to the following conditions:
>
> The above copyright notice and this permission notice shall be
> included in all copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
> EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
> MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
> NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS
> BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN
> ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN
> CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
> SOFTWARE.

Confira o texto completo e o aviso de copyright no repositório do
pacote ao compilar; o Xcode baixa o pacote com a licença dele.

## Plataforma Apple

- **CryptoKit** (AES-256-GCM), **SwiftUI**, **Foundation** e demais
  frameworks do iOS: parte do SDK da Apple, usados conforme o acordo
  de licença do Xcode/Apple Developer Program de quem compila.
- **Xcode**: ferramenta de construção, não vai dentro do aplicativo.

## Testes de compatibilidade (não vão no aplicativo)

- **argon2-cffi** (MIT) e **cryptography** (Apache License 2.0 / BSD):
  usados no Linux para gerar/conferir o vetor fictício de teste.
- **ReportLab** (BSD): gera o PDF do manual com índice clicável.

O restante do código deste diretório é do Seu Bit LABS. A licença
desse código ainda não foi definida pelo autor; não publique na App
Store em nome do Seu Bit LABS sem combinar com ele.
