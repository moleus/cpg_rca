use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

my @waves=qw(original ninth tenth eleventh twelfth thirteenth fourteenth);
my (%groups,%all,%by,%seed);
for my $w (@waves) {
    my $rows=index_by("results/$w-pairs.csv",'issue');
    my $test=$w eq 'fourteenth' ? undef : $w eq 'original' ? $rows
        : index_by("whole/results/$w/eligibility.csv",'issue');
    for my $q (keys %$rows) {
        die "$q repeated" if $all{$q};
        $all{$q}=$w;
        $groups{$w}{$q}=1;
        next unless $test;
        my $flag=$w eq 'original' ? 'strict' : 'primary';
        die "$q flag" unless $test->{$q}{$flag}=~/^[01]$/;
        if ($test->{$q}{$flag}) {
            $groups{"$w.strict"}{$q}=1;
            $groups{'historical.strict'}{$q}=1 if $w ne 'original';
        }
    }
}
for my $r (rows('whole/results/original-witness/roots.csv.gz')) {
    next unless $r->{role}=~/frame/;
    my ($stem,$lo,$hi,$method)=$r->{method}=~m{(?:^|/)([^/]+)\.java:(\d+)-(\d+) (.+)$} or die $r->{method};
    push @{$seed{join("\t",$r->{issue},$stem,$method)}},[$lo,$hi];
}
for my $file ('results/caller-lines.tsv','results/site-pairs.tsv.gz') {
    for my $r (rows($file)) {
        my ($q,$stem,$method,$line,$callee,$n)=@$r{qw(issue stem method line callee count)};
        die $q unless exists($all{$q}) && ($all{$q} eq 'original')==($file eq 'results/caller-lines.tsv');
        my $key=join("\t",$q,$stem,$method);
        die "$q pair" unless $n=~/^[1-9]\d*$/ && $line=~/^[1-9]\d*$/ && length($callee)
            && !exists($by{$q}{$key}{$line}{$callee});
        $by{$q}{$key}{$line}{$callee}=$n;
    }
}
print join(',',qw(group reports observed occurrences tuples positions multiple disputed
    with_owner with_inside with_outside only_outside with_ambiguous)),"\n";
for my $g (sort keys %groups) {
    my $original=$g=~/^original/;
    my ($observed,$events,$pairs,$positions,$multi,$conflict,$owner,$inside,$outside,$only,$overlap)=(0)x11;
    for my $q (keys %{$groups{$g}}) {
        next unless $by{$q};
        ++$observed;
        my ($a,$b,$c,$d,$e)=(0)x5;
        for my $key (keys %{$by{$q}}) {
            for my $line (keys %{$by{$q}{$key}}) {
                ++$positions;
                my @calls=values %{$by{$q}{$key}{$line}};
                $pairs+=@calls;
                $events+=$_ for @calls;
                if (@calls>1) { ++$multi; $e=1 }
                next unless $original && exists $seed{$key};
                $a=1;
                my $n=grep { $_->[0]<=$line && $line<=$_->[1] } @{$seed{$key}};
                if ($n) { $b=1 } else { $c=1 }
                $d=1 if $n>1;
            }
        }
        $owner+=$a;
        $inside+=$b;
        $outside+=$c;
        ++$only if $c && !$b;
        $overlap+=$d;
        $conflict+=$e;
    }
    print join(',',$g,scalar keys %{$groups{$g}},$observed,$events,$pairs,$positions,$multi,$conflict,
        $original ? ($owner,$inside,$outside,$only,$overlap) : ('')x5),"\n";
}
