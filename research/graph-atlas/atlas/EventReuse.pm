package EventReuse;
use strict;
use warnings FATAL => 'all';
use Exporter 'import';
use NamedLogs qw(categories);
our @EXPORT_OK=qw(profile compare_events);

sub shape {
    my $s=shift;
    $s =~ s/\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b/<uuid>/ig;
    $s =~ s/\b0x[0-9a-f]+\b/<hex>/ig;
    $s =~ s/\d+/#/g;
    $s =~ s/\s+/ /g;
    return $s;
}

sub profile {
    my ($logs,$headers,$frames,$gold)=@_;
    my @text;
    for (@$logs) {
        my ($line)=/(\b(?:TRACE|DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL)\b.*)/s;
        die 'level' unless defined $line;
        $line =~ s/\s+$//;
        push @text,$line;
    }
    my $categories=categories(@$logs);
    my @series=map {shape($_)} @text;
    my %r;
    $r{line}{$_}=1 for @text;
    $r{shape}{$_}=1 for @series;
    $r{error}{$_}=1 for grep {/^(?:ERROR|FATAL)\b/} @series;
    $r{category}{$_}=1 for keys %$categories;
    $r{header}{shape($_)}=1 for @$headers;
    for (@$frames) {
        my ($name)=/^(.+)\([^()]+\)$/ or die 'frame';
        $r{frame}{$name}=1;
    }
    $r{sequence}{join("\n",@series)}=1 if @text;
    $r{combined}{join("\n",@series,"\0",(map {shape($_)} @$headers),"\0",(map {shape($_)} @$frames))}=1 if @text;
    for my $s (@$gold) {
        my ($file,$name)=$s=~m{^(.+\.java):\d+-\d+ (.+)$} or die 'method';
        $r{file}{$file}=1;
        $r{method}{"$file $name"}=1;
    }
    return \%r;
}

sub compare_events {
    my ($x,$y)=@_;
    my %out;
    for my $k (qw(line shape error category header frame sequence combined file method)) {
        my ($a,$b)=map {$_->{$k}//{}} ($x,$y);
        ($a,$b)=($b,$a) if keys(%$b)<keys(%$a);
        $out{$k}=scalar grep {exists $b->{$_}} keys %$a;
        $out{subset}=0+!!($out{$k} && $out{$k}==keys(%$a)) if $k eq 'shape';
    }
    return \%out;
}

1;
