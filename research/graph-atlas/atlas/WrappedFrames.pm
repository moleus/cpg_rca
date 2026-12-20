package WrappedFrames;
use strict;
use warnings;
use HTML::Entities qw(decode_entities);
use Exporter 'import';
our @EXPORT_OK = qw(body framed repaired);

sub body { return scalar decode_entities(scalar decode_entities($_[0] // '')) }

sub framed {
    my ($text) = @_;
    my @out;
    while ($text =~ /(?<![\w\$])([\w.\$]+)\.([\w\$<>]+)\s*\(\s*(?:([\w\$]+)\.java(?::(\d+))?|Unknown Source|Native Method)\s*\)/ug) {
        my ($cls,$name,$file,$ln) = ($1,$2,$3,$4);
        $cls =~ s/^.*\.//;
        $name = (split /\$/, $cls)[-1] if $name eq '<init>';
        $name = $1 if $name =~ /^lambda\$([^\$]*)/;
        $file //= (split /\$/, $cls)[0];
        push @out, [$file,$name,$ln // 0];
    }
    return @out;
}

sub repaired {
    my ($text) = @_;
    my @lines = split /\r\n?|\n/, $text;
    my @joins;
    for (my $i=0; $i<@lines; $i++) {
        next unless $lines[$i] =~ /\bat[ \t]+([\w.\$\@\/<>():-]+)$/u;
        my $token = $1;
        next if index($token, ')') >= 0;
        for (my $j=$i+1; $j<@lines; $j++) {
            last unless length($lines[$j]) && $lines[$j] =~ /^([\w.\$\@\/<>(:-]*)(\).*)?$/u;
            my ($part,$tail) = ($1,$2);
            $token .= $part;
            next unless defined $tail;
            last unless $token =~ m{^(?:[\w.\$\@/-]+/)?([\w.\$]+)\.([\w\$<>]+)\(([\w\$]+)\.java:(\d+)$}u;
            my ($class,$file,$ln) = ($1,$3,$4);
            $class =~ s/^.*\.//;
            last unless ($class eq $file || index($class,$file.'$') == 0) && $ln > 0 && $ln < 2**31;
            push @joins, [$i,$j,length($lines[$i])];
            $lines[$i] .= join('', @lines[$i+1..$j]);
            @lines[$i+1..$j] = ('') x ($j-$i);
            $i = $j;
            last;
        }
    }
    return (join("\n", @lines), \@joins);
}

1;
