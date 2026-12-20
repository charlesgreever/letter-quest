export function sound(game) {
  let ctx, reading, pending;
  const saved = localStorage.getItem('lq_reader');
  game.voice = game.voices.some((v) => v.id === saved) ? saved : game.voices[0]?.id || 'teacher';
  game.speed = localStorage.getItem('lq_speed') === 'slow' ? 'slow' : 'normal';
  game.preview = () => game.speak('Spell the word. Sheep. The sheep is on the farm.', undefined, true);
  game.setSpeed = (speed) => {
    game.speed = speed;
    localStorage.setItem('lq_speed', speed);
    game.preview();
  };
  game.muted = localStorage.getItem('lq_mute') === '1';
  game.setVoice = (id) => {
    game.voice = id;
    localStorage.setItem('lq_reader', id);
    game.preview();
  };
  function stop() {
    pending = null;
    reading?.abort();
    reading = null;
    window.speechSynthesis?.cancel();
  }
  game.stopSpeech = stop;
  game.toggleSound = () => {
    game.muted = !game.muted;
    localStorage.setItem('lq_mute', game.muted ? '1' : '0');
    stop();
    game.chime();
  };
  game.chime = (hz = 520, win = false) => {
    if (game.muted || !window.AudioContext) return;
    ctx ??= new AudioContext();
    if (ctx.state === 'suspended') ctx.resume();
    (win ? [1, 1.25, 1.5, 2] : [1]).forEach((ratio, i) => {
      const o = ctx.createOscillator(),
        gain = ctx.createGain(),
        t = ctx.currentTime + i * 0.1;
      o.type = 'triangle';
      o.frequency.value = hz * ratio;
      gain.gain.setValueAtTime(win || pending ? 0.05 : 0.14, t);
      gain.gain.exponentialRampToValueAtTime(0.001, t + 0.21);
      o.connect(gain);
      gain.connect(ctx.destination);
      o.start(t);
      o.stop(t + 0.22);
    });
  };
  // Resolve on playback completion, including cancellation and unavailable audio.
  // A page left in the background may throttle timers, so follow the media clock.
  function playClip(url, cues, duration, highlight, signal) {
    const clip = new Audio(url);
    clip.playbackRate = game.speed === 'slow' ? 0.82 : 1;
    clip.preservesPitch = true;
    return new Promise((resolve, reject) => {
      let frame,
        next = 0,
        finished = false;
      const tick = () => {
        while (next < cues.length && cues[next][0] <= clip.currentTime * 1000) highlight(cues[next++]);
        if (next < cues.length) frame = requestAnimationFrame(tick);
      };
      let timer = setTimeout(done, 25000);
      function done(failure) {
        if (finished) return;
        finished = true;
        clearTimeout(timer);
        cancelAnimationFrame(frame);
        signal.removeEventListener('abort', done);
        clip.onended = clip.onerror = clip.onloadedmetadata = null;
        clip.pause();
        highlight?.(null);
        if (!signal.aborted && (clip.error || failure instanceof Error)) reject(clip.error || failure);
        else resolve();
      }
      clip.onloadedmetadata = () => {
        if (!Number.isFinite(clip.duration)) return;
        const seconds = clip.duration / clip.playbackRate;
        clearTimeout(timer);
        timer = setTimeout(done, seconds * 1000 + 5000);
        duration?.(seconds);
      };
      signal.addEventListener('abort', done, { once: true });
      clip.onended = clip.onerror = done;
      clip
        .play()
        .then(() => {
          if (!finished) tick();
        })
        .catch(done);
    });
  }

  function fallback(text, signal) {
    const local = window.speechSynthesis
      ?.getVoices()
      .find((v) => v.localService && v.lang.startsWith('en'));
    if (!local || !text || signal.aborted) return;
    const u = new SpeechSynthesisUtterance(text);
    u.lang = 'en-US';
    u.voice = local;
    u.rate = game.speed === 'slow' ? 0.67 : 0.82;
    return new Promise((resolve) => {
      const timer = setTimeout(done, 15000);
      function done() {
        clearTimeout(timer);
        signal.removeEventListener('abort', done);
        resolve();
      }
      u.onend = u.onerror = done;
      signal.addEventListener('abort', done, { once: true });
      window.speechSynthesis.speak(u);
    });
  }

  async function say(path, text, duration, highlight) {
    const controller = (reading = new AbortController());
    const { signal } = controller;
    const timeout = setTimeout(() => controller.abort(), 8500);
    let url;
    try {
      const res = await fetch(path + '&v=' + encodeURIComponent(game.voice), { signal });
      if (!res.ok) throw new Error('Server voice unavailable');
      const cues = highlight ? JSON.parse(res.headers.get('X-Phonics') || '[]') : [];
      const blob = await res.blob();
      if (signal.aborted) return;
      clearTimeout(timeout);
      url = URL.createObjectURL(blob);
      await playClip(url, cues, duration, highlight, signal);
    } catch {
      clearTimeout(timeout);
      await fallback(text, signal);
    } finally {
      clearTimeout(timeout);
      if (url) URL.revokeObjectURL(url);
      if (reading === controller) reading = null;
    }
  }

  game.speak = (text, duration, preview = false) => {
    stop();
    if ((game.muted && !preview) || !text) return;
    return say('/api/say?t=' + encodeURIComponent(text), text, duration);
  };

  game.speakHint = (text) => {
    if (pending) pending.hint = text;
    else game.speak(text);
  };

  // A pickup interrupts the hunt prompt. Further pickups wait their turn, even
  // when a fast player grabs the last two letters almost simultaneously.
  game.phonics = (word, index, finish, highlight) => {
    if (game.muted) return Promise.resolve();
    if (!pending) {
      stop();
      pending = { tail: Promise.resolve() };
    }
    const queue = pending;
    queue.hint = null;
    const params = new URLSearchParams({ word, index, finish: finish ? '1' : '0' });
    const backup = (index >= 0 ? word[index].toUpperCase() + '. ' : '') + (finish ? word + '.' : '');
    const task = queue.tail.then(() => {
      if (queue === pending) return say('/api/phonics?' + params, backup, undefined, highlight);
    });
    queue.tail = task;
    return task.finally(() => {
      if (queue === pending && queue.tail === task) {
        pending = null;
        if (queue.hint) game.speak(queue.hint);
      }
    });
  };
}
