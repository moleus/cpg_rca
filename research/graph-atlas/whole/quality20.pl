use strict;
use warnings FATAL => 'all';
use FindBin;
use lib "$FindBin::Bin/../atlas";
use ApacheFields qw(log_lines);
use ReportChannels qw(observations);
use JSON::PP qw(encode_json decode_json);

# Partition severity-bearing lines without asserting that rejected prose was a log.
while (<STDIN>) {
    my $text=decode_json($_);
    my %q=map {$_=>0} qw(severity_any embedded_frame late_level format_rejected rejected_level_bracket rejected_bracket_level rejected_start rejected_other
        accepted clipped chars_lost accepted_error accepted_time distinct_time
        reversals same_second distinct_ticks millis_or_finer java_frame_lines unknown_source native_method
        exception_headers frame_records frame_elisions elided_frames);
    my (%times,%ticks,$previous);
    for my $l (split /\R|\x1c|\x1d|\x1e/,$text) {
        $q{java_frame_lines}++ if $l=~/^\s*at\s+.*\.java:\d+\)/;
        $q{unknown_source}++ if $l=~/^\s*at\s+.*\(Unknown Source\)/;
        $q{native_method}++ if $l=~/^\s*at\s+.*\(Native Method\)/;
        if ($l=~/^\s*(?:\.\.\.|\x{2026})\s*(\d+)\s+(?:more|common frames omitted)\b/i) {
            $q{frame_elisions}++; $q{elided_frames}+=$1;
        }
        next unless $l=~/\b(?:TRACE|DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL)\b/u;
        $q{severity_any}++;
        my @logs=log_lines($l);
        my $prefix=substr($l,0,180);
        if (!@logs) {
            if ($l=~/\bat [\w.\$]+\([^()]*\.java:\d+\)/u) {$q{embedded_frame}++}
            elsif ($prefix!~/\b(?:TRACE|DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL)\b/u) {$q{late_level}++}
            else {
                $q{format_rejected}++;
                my $level=qr/(?:TRACE|DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL)\b/u;
                if ($l=~/^\s*$level\s+\[[^\]]+\]/u) {$q{rejected_level_bracket}++}
                elsif ($l=~/^\s*\[\s*$level\s*\]/u) {$q{rejected_bracket_level}++}
                elsif ($l=~/^\s*$level/u) {$q{rejected_start}++}
                else {$q{rejected_other}++}
            }
            next;
        }
        die 'split' unless @logs==1 && $logs[0] eq substr($l,0,2000);
        $q{accepted}++;
        $q{accepted_error}++ if $prefix=~/\b(?:ERROR|FATAL)\b/u;
        if (length($l)>2000) {$q{clipped}++; $q{chars_lost}+=length($l)-2000}
        if ($prefix=~/\b(\d{1,2}):(\d\d):(\d\d)\b(?:[.,](\d{1,9}))?/u && $1<24 && $2<60 && $3<60) {
            my $t=3600*$1+60*$2+$3;
            my $fraction=$4 // '';
            $q{millis_or_finer}++ if length($fraction)>=3;
            $ticks{$t.'.'.substr($fraction.'000000000',0,9)}++;
            $q{accepted_time}++; $times{$t}++;
            $q{reversals}++ if defined($previous) && $previous>$t;
            $q{same_second}++ if defined($previous) && $previous==$t;
            $previous=$t;
        }
    }
    my ($logs,$headers,$frames)=observations($text);
    $q{distinct_ticks}=scalar keys %ticks;
    $q{distinct_time}=scalar keys %times;
    $q{frame_records}=scalar @$frames;
    $q{exception_headers}=scalar grep { !/^\s*Suppressed:/ } @$headers;
    die 'coverage' unless $q{accepted}==@$logs && $q{severity_any}==
        $q{embedded_frame}+$q{late_level}+$q{format_rejected}+$q{accepted};
    print encode_json(\%q),"\n";
}
