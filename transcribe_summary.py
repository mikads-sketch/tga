#!/usr/bin/env python3
"""
Скрипт для транскрибации MP3 файла по ссылке и выделения ключевых моментов.

Использование:
    python transcribe_summary.py <ссылка_на_mp3>

Пример:
    python transcribe_summary.py https://example.com/audio.mp3
"""

import sys
import os
import subprocess
import tempfile
import whisper


def download_audio(url: str, output_path: str) -> bool:
    """Скачивает аудиофайл по ссылке с помощью yt-dlp."""
    print(f"📥 Скачивание аудио из: {url}")
    try:
        subprocess.run([
            "yt-dlp",
            "-x",  # Извлечь аудио
            "--audio-format", "mp3",
            "-o", output_path,
            url
        ], check=True, capture_output=False)
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Ошибка при скачивании: {e}")
        return False


def transcribe_audio(audio_path: str, model_size: str = "base") -> dict:
    """Транскрибирует аудиофайл с помощью Whisper."""
    print(f"\n🎙️ Транскрибация файла: {audio_path}")
    print(f"Используемая модель Whisper: {model_size}")
    
    model = whisper.load_model(model_size)
    result = model.transcribe(audio_path, language="ru")
    
    return result


def extract_key_points(transcription: dict) -> list:
    """
    Выделяет ключевые моменты из транскрипции.
    Использует эвристики для определения важных частей:
    - Долгие сегменты без пауз
    - Сегменты с определенными ключевыми словами
    - Начало и конец речи
    """
    segments = transcription.get("segments", [])
    
    if not segments:
        return []
    
    # Ключевые слова, указывающие на важность (можно расширить)
    importance_keywords = [
        "важно", "главное", "основное", "ключевой", "суть",
        "итог", "вывод", "запомните", "обратите внимание",
        "во-первых", "во-вторых", "в-третьих", "самое главное",
        "короче говоря", "таким образом", "следовательно",
        "важнейший", "критично", "принципиально", "значительно"
    ]
    
    key_points = []
    
    # Добавляем первый и последний сегмент как важные
    if len(segments) > 0:
        first = segments[0]
        key_points.append({
            "time": f"{format_time(first['start'])} - {format_time(first['end'])}",
            "text": first["text"].strip(),
            "reason": "Начало речи"
        })
    
    if len(segments) > 1:
        last = segments[-1]
        key_points.append({
            "time": f"{format_time(last['start'])} - {format_time(last['end'])}",
            "text": last["text"].strip(),
            "reason": "Завершение речи"
        })
    
    # Ищем сегменты с ключевыми словами
    for i, segment in enumerate(segments):
        text_lower = segment["text"].lower()
        
        for keyword in importance_keywords:
            if keyword in text_lower:
                key_points.append({
                    "time": f"{format_time(segment['start'])} - {format_time(segment['end'])}",
                    "text": segment["text"].strip(),
                    "reason": f"Ключевое слово: '{keyword}'"
                })
                break
    
    # Находим самые длинные сегменты (обычно содержат больше информации)
    sorted_by_length = sorted(
        enumerate(segments),
        key=lambda x: len(x[1]["text"]),
        reverse=True
    )
    
    # Добавляем топ-3 самых длинных сегмента, если они еще не добавлены
    added_indices = {kp.get("_orig_idx", -1) for kp in key_points if "_orig_idx" in kp}
    
    for idx, segment in sorted_by_length[:3]:
        if idx not in added_indices and len(segment["text"]) > 50:
            key_points.append({
                "time": f"{format_time(segment['start'])} - {format_time(segment['end'])}",
                "text": segment["text"].strip(),
                "reason": "Развернутый фрагмент"
            })
    
    # Удаляем дубликаты по времени
    seen_times = set()
    unique_key_points = []
    for kp in key_points:
        if kp["time"] not in seen_times:
            seen_times.add(kp["time"])
            unique_key_points.append(kp)
    
    # Сортируем по времени
    unique_key_points.sort(key=lambda x: float(x["time"].split(" - ")[0].replace(":", ".")))
    
    return unique_key_points


def format_time(seconds: float) -> str:
    """Форматирует время в формате ЧЧ:ММ:СС."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    else:
        return f"{minutes:02d}:{secs:02d}"


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    
    audio_url = sys.argv[1]
    
    # Создаем временный файл для скачанного аудио
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp_file:
        temp_audio_path = tmp_file.name
    
    try:
        # Скачиваем аудио
        if not download_audio(audio_url, temp_audio_path):
            sys.exit(1)
        
        # Транскрибируем
        transcription = transcribe_audio(temp_audio_path)
        
        # Выводим полную транскрипцию
        print("\n" + "="*80)
        print("📝 ПОЛНАЯ ТРАНСКРИПЦИЯ:")
        print("="*80)
        print(transcription["text"])
        
        # Выделяем ключевые моменты
        key_points = extract_key_points(transcription)
        
        print("\n" + "="*80)
        print("🎯 КЛЮЧЕВЫЕ МОМЕНТЫ (САМАЯ СОЛЬ):")
        print("="*80)
        
        if key_points:
            for i, point in enumerate(key_points, 1):
                print(f"\n{i}. [{point['time']}]")
                print(f"   💡 {point['text']}")
                print(f"   📌 Причина: {point['reason']}")
        else:
            print("Не удалось выделить ключевые моменты.")
        
        print("\n" + "="*80)
        
    finally:
        # Очищаем временный файл
        if os.path.exists(temp_audio_path):
            os.remove(temp_audio_path)


if __name__ == "__main__":
    main()
