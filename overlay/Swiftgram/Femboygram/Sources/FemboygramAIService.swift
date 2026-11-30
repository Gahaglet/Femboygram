import Foundation

public enum FemboygramAIError: LocalizedError {
    case disabled
    case notConfigured
    case invalidEndpoint
    case emptyResponse
    case server(String)
    case transport(String)

    public var errorDescription: String? {
        switch self {
        case .disabled:
            return "Femboygram AI выключен в настройках."
        case .notConfigured:
            return "Заполни API-ключ, endpoint и модель в настройках Femboygram AI."
        case .invalidEndpoint:
            return "Некорректный endpoint Femboygram AI."
        case .emptyResponse:
            return "Модель вернула пустой ответ."
        case .server(let message):
            return "Femboygram AI: \(message)"
        case .transport(let message):
            return "Не удалось связаться с Femboygram AI: \(message)"
        }
    }
}

/// Small OpenAI-compatible client. It deliberately knows nothing about chats:
/// the composer passes plain text in and receives plain text out, which keeps
/// the Telegram UI patch tiny and testable.
public final class FemboygramAIService {
    public static let shared = FemboygramAIService()

    private let session: URLSession

    private init() {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.timeoutIntervalForRequest = 60.0
        configuration.timeoutIntervalForResource = 90.0
        configuration.httpAdditionalHeaders = ["Accept": "application/json"]
        self.session = URLSession(configuration: configuration)
    }

    public func rewrite(text: String, completion: @escaping (Result<String, Error>) -> Void) {
        self.request(
            system: FemboygramSettings.systemPrompt,
            user: text,
            temperature: 0.8,
            maxTokens: 2048,
            completion: completion
        )
    }

    /// "Chat TL;DR": the composer sends `/tldr <текст>` and receives a short
    /// bullet summary. It is deliberately a separate system prompt so the
    /// persona used for rewriting does not leak into the summary.
    public func summarize(text: String, completion: @escaping (Result<String, Error>) -> Void) {
        self.request(
            system: "Ты — редактор Femboygram. Сделай краткое TL;DR текста на русском языке: 3–6 пунктов, только факты, без вступлений и воды. Если в тексте есть решения или просьбы, вынеси их в конце отдельным пунктом.",
            user: text,
            temperature: 0.2,
            maxTokens: 700,
            completion: completion
        )
    }

    private func request(system: String, user: String, temperature: Double, maxTokens: Int, completion: @escaping (Result<String, Error>) -> Void) {
        let trimmed = user.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else {
            self.finish(.failure(FemboygramAIError.emptyResponse), completion: completion)
            return
        }
        guard FemboygramSettings.isAIEnabled else {
            self.finish(.failure(FemboygramAIError.disabled), completion: completion)
            return
        }
        guard FemboygramSettings.isConfigured else {
            self.finish(.failure(FemboygramAIError.notConfigured), completion: completion)
            return
        }
        guard let url = URL(string: FemboygramSettings.endpoint),
              let scheme = url.scheme?.lowercased(),
              scheme == "https" || scheme == "http" else {
            self.finish(.failure(FemboygramAIError.invalidEndpoint), completion: completion)
            return
        }

        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.setValue("Bearer " + FemboygramSettings.apiKey, forHTTPHeaderField: "Authorization")
        request.setValue("Femboygram/1.0", forHTTPHeaderField: "User-Agent")

        let body: [String: Any] = [
            "model": FemboygramSettings.model,
            "messages": [
                ["role": "system", "content": system],
                ["role": "user", "content": trimmed]
            ],
            "temperature": temperature,
            "max_tokens": maxTokens,
            "stream": false
        ]

        do {
            request.httpBody = try JSONSerialization.data(withJSONObject: body, options: [])
        } catch {
            self.finish(.failure(FemboygramAIError.server("не удалось собрать запрос")), completion: completion)
            return
        }

        self.session.dataTask(with: request) { data, response, error in
            if let error {
                self.finish(.failure(FemboygramAIError.transport(error.localizedDescription)), completion: completion)
                return
            }
            guard let http = response as? HTTPURLResponse else {
                self.finish(.failure(FemboygramAIError.transport("пустой HTTP-ответ")), completion: completion)
                return
            }
            guard let data, !data.isEmpty else {
                self.finish(.failure(FemboygramAIError.emptyResponse), completion: completion)
                return
            }

            let json = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any]
            if !(200..<300).contains(http.statusCode) {
                let message = ((json?["error"] as? [String: Any])?["message"] as? String)
                    ?? "HTTP \(http.statusCode)"
                self.finish(.failure(FemboygramAIError.server(message)), completion: completion)
                return
            }

            guard let choices = json?["choices"] as? [[String: Any]],
                  let message = choices.first?["message"] as? [String: Any],
                  let content = message["content"] as? String else {
                self.finish(.failure(FemboygramAIError.emptyResponse), completion: completion)
                return
            }

            let cleaned = content.trimmingCharacters(in: .whitespacesAndNewlines)
            if cleaned.isEmpty {
                self.finish(.failure(FemboygramAIError.emptyResponse), completion: completion)
            } else {
                self.finish(.success(cleaned), completion: completion)
            }
        }.resume()
    }

    /// Used by the settings screen as a cheap "is this key alive?" probe.
    public func testConnection(completion: @escaping (Result<String, Error>) -> Void) {
        self.rewrite(text: "Ответь одним словом: работает", completion: completion)
    }

    private func finish(_ result: Result<String, Error>, completion: @escaping (Result<String, Error>) -> Void) {
        DispatchQueue.main.async {
            completion(result)
        }
    }
}
