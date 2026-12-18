function [summary, frames] = analyze_animal_sounds(inputDir, outputDir)
%ANALYZE_ANIMAL_SOUNDS Batch spectrogram, flatness and periodicity analysis.
% Run with no arguments for the project shortlist, or supply input/output
% directories. Input WAVs are grouped in one subdirectory per category.
% Requires MATLAB with exportgraphics (R2020a or later). No extra toolbox.

scriptDir = fileparts(mfilename('fullpath'));
if nargin < 1 || isempty(inputDir)
    shortlist = '我覺得不錯的';
    inputDir = fullfile(scriptDir, '..', 'ASAS_Final_Project_SoundFile', shortlist);
end
if nargin < 2 || isempty(outputDir)
    outputDir = fullfile(scriptDir, 'matlab-results');
end

files = dir(fullfile(inputDir, '*', '*.wav'));
if isempty(files)
    error('No category WAV files found in %s.', inputDir);
end
if ~isfolder(outputDir)
    mkdir(outputDir);
end

fs = 44100;
nfft = 2048;
hop = 512;
window = 0.5 - 0.5*cos(2*pi*(0:nfft-1)'/(nfft-1));
freq = (0:nfft/2)' * fs/nfft;
band = freq >= 80 & freq <= 10000;
lags = ceil(fs/5000):floor(fs/100);
summaryRows = cell(numel(files), 1);
frameRows = cell(numel(files), 1);

for idx = 1:numel(files)
    file = files(idx);
    [~, category] = fileparts(file.folder);
    [x, rate] = audioread(fullfile(file.folder, file.name));
    if rate ~= fs || size(x, 2) ~= 1 || numel(x) < nfft
        error('Expected a mono 44.1 kHz WAV with at least %d samples: %s.', nfft, file.name);
    end
    peak = max(abs(x));
    if peak > 0
        x = x * (0.9/peak);
    end
    duration = numel(x)/fs;

    % Build a matrix with one full window per column, without edge padding.
    starts = 0:hop:(numel(x)-nfft);
    time = (starts + (nfft-1)/2)/fs;
    centered = x((1:nfft)' + starts);
    centered = centered - mean(centered, 1);
    rmsValue = sqrt(mean(centered.^2, 1));
    active = rmsValue >= max(max(rmsValue)*10^(-30/20), 1e-12);

    spectrum = fft(centered .* window, nfft, 1);
    power = abs(spectrum(1:nfft/2+1, :)).^2;

    % Flatness = 10 log10(geometric mean power / arithmetic mean power).
    selected = power(band, :);
    average = mean(selected, 1);
    valid = active & average > 0;
    sf = nan(size(time));
    floored = max(selected(:, valid), average(valid)*1e-12);
    sf(valid) = 10/log(10) * (mean(log(floored), 1) - log(average(valid)));

    % FFT-based linear autocorrelation using overlap-specific normalization.
    acf = ifft(abs(fft(centered, 2*nfft, 1)).^2, [], 1, 'symmetric');
    energy = [zeros(1, numel(time)); cumsum(centered.^2, 1)];
    overlap = sqrt(energy(nfft-lags+1, :) .* max(0, energy(end, :) - energy(lags+1, :)));
    acf = acf(lags+1, :);
    rho = zeros(size(acf));
    nonzero = overlap > 0;
    rho(nonzero) = acf(nonzero) ./ overlap(nonzero);
    interior = rho(2:end-1, :);
    peaks = interior > rho(1:end-2, :) & interior >= rho(3:end, :);
    interior(~peaks) = 0;
    tone = min(1, max(0, max(interior, [], 1)));
    tone(~active) = NaN;

    [~, stem] = fileparts(file.name);
    plotPath = fullfile('plots', category, [stem '.png']);
    plotDir = fullfile(outputDir, 'plots', category);
    if ~isfolder(plotDir)
        mkdir(plotDir);
    end
    writePlot(fullfile(outputDir, plotPath), [category ' / ' file.name], ...
        time, duration, freq, power, sf, tone, active, hop/fs);

    sfStats = quartiles(sf);
    toneStats = quartiles(tone);
    summaryRows{idx} = table(string(category), string(file.name), duration, ...
        numel(time), nnz(active), 100*mean(active), sfStats(1), sfStats(2), ...
        sfStats(3), toneStats(1), toneStats(2), toneStats(3), ...
        string(strrep(plotPath, filesep, '/')), 'VariableNames', ...
        {'category','file','duration_s','frames','active_frames','active_pct', ...
        'flatness_db_p25','flatness_db_median','flatness_db_p75','tonality_p25', ...
        'tonality_median','tonality_p75','plot'});
    frameRows{idx} = table(repmat(string(category), numel(time), 1), ...
        repmat(string(file.name), numel(time), 1), time', double(active'), ...
        20*log10(max(rmsValue', 1e-15)), sf', tone', 'VariableNames', ...
        {'category','file','center_s','active','rms_dbfs_normalized','flatness_db','tonality'});
    fprintf('[%d/%d] %s / %s\n', idx, numel(files), category, file.name);
end

summary = sortrows(vertcat(summaryRows{:}), {'category','file'});
frames = sortrows(vertcat(frameRows{:}), {'category','file','center_s'});
writetable(summary, fullfile(outputDir, 'summary.csv'));
writetable(frames, fullfile(outputDir, 'frames.csv'));
fprintf('Saved %d plots and %d frames to %s\n', height(summary), height(frames), outputDir);
end


function values = quartiles(x)
% Linear interpolation at ranks 1 + (n-1)*p, matching NumPy's default.
x = sort(x(isfinite(x)));
if isempty(x)
    values = nan(1, 3);
    return;
end
ranks = 1 + (numel(x)-1)*[0.25 0.5 0.75];
lo = floor(ranks);
hi = ceil(ranks);
values = x(lo) + (ranks-lo).*(x(hi)-x(lo));
end


function writePlot(path, label, time, duration, freq, power, sf, tone, active, hopSeconds)
fig = figure('Visible', 'off', 'Color', 'w', 'Position', [100 100 1080 735]);
cleanup = onCleanup(@() close(fig));
layout = tiledlayout(fig, 4, 1, 'TileSpacing', 'compact', 'Padding', 'compact');
title(layout, label, 'Interpreter', 'none', 'FontWeight', 'bold', 'Color', [0.12 0.16 0.22]);

ax1 = nexttile(layout, [2 1]);
reference = max(max(power(:)), realmin);
imagesc(ax1, time, freq/1000, 10*log10(max(power/reference, 1e-15)));
axis(ax1, 'xy');
ylim(ax1, [0 10]);
caxis(ax1, [-75 0]);
colormap(ax1, parula);
cb = colorbar(ax1);
cb.Color = [0.12 0.16 0.22];
cb.Label.String = 'dB relative to file peak';
cb.Layout.Tile = 'east';
ylabel(ax1, 'Frequency (kHz)');
title(ax1, 'Spectrogram | Hann 2048 | Hop 512');

ax2 = nexttile(layout);
drawTrace(ax2, time, sf, active, hopSeconds, [-100 0], [0 0.45 0.55]);
ylabel(ax2, 'dB');
title(ax2, 'Spectral Flatness (80 Hz to 10 kHz)');

ax3 = nexttile(layout);
drawTrace(ax3, time, tone, active, hopSeconds, [0 1], [0.48 0.22 0.58]);
ylabel(ax3, 'Score');
title(ax3, 'Tonality (normalized autocorrelation)');
xlabel(ax3, 'Time (s)');

linkaxes([ax1 ax2 ax3], 'x');
xlim(ax3, [0 duration]);
ink = [0.12 0.16 0.22];
for ax = [ax1 ax2 ax3]
    set(ax, 'Color', [0.97 0.98 0.99], 'XColor', ink, 'YColor', ink, ...
        'GridColor', ink, 'FontSize', 11);
    set([ax.Title ax.XLabel ax.YLabel], 'Color', ink);
end
ax1.XTickLabel = [];
ax2.XTickLabel = [];
exportgraphics(fig, path, 'Resolution', 150);
end


function drawTrace(ax, time, values, active, hopSeconds, limits, color)
hold(ax, 'on');
edges = diff([false, ~active, false]);
starts = find(edges == 1);
ends = find(edges == -1)-1;
for idx = 1:numel(starts)
    left = time(starts(idx))-hopSeconds/2;
    right = time(ends(idx))+hopSeconds/2;
    patch(ax, [left right right left], limits([1 1 2 2]), [0.89 0.91 0.93], ...
        'EdgeColor', 'none');
end
plot(ax, time, values, 'Color', color, 'LineWidth', 1);
ylim(ax, limits);
grid(ax, 'on');
box(ax, 'on');
end
