use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
my $root="whole/results";
my $cases=index_by("results/line-ceiling-cases.csv","issue");
my $src=index_by("$root/line-transfer/sources.csv","issue");
my $g=index_by("$root/routes/inventory.csv","issue");
my $older=index_by("$root/alternatives/graphs.csv","issue");
my $later=index_by("$root/pm-returns/graphs.csv","issue");
my $recent=index_by("$root/pm-returns/edits.csv",qw(issue id));
my $paths=index_by("$root/pm-returns/paths.csv",qw(issue id view));
my (%rows,%walk);
for my $e (rows("$root/line-transfer/edits.csv")) {
    next unless $e->{model} eq "registered";
    my ($k,$i)=@$e{qw(issue id)};
    die "duplicate $k $i" if $rows{$k}{$i};
    $rows{$k}{$i}=$e;
}
open my $f,'-|',qw(xz -dc),"$root/alternatives/walks.tsv.xz" or die $!;
die "schema" unless <$f> eq "issue\tchannel\tid\tdistance\tflags\tstart\n";
while (<$f>) {
    next unless /^([^\t]+)\t([13])\t([^\t]+)\t/;
    my ($k,$ch,$i)=($1,$2,$3);
    next unless exists $rows{$k} && exists $rows{$k}{$i};
    my (undef,undef,undef,$d,$flags,$start)=split /\t/;
    die "bad walk $k $i" if $walk{$k}{$i}{$ch} || $d<1 || $start<1 || $ch==3 && ($flags&4);
    $walk{$k}{$i}{$ch}=[$d,$flags];
}
close $f or die "xz failed";
print join(',',qw(wave issue repo overlap id rank original consistent first_mismatch)),"\n";
for my $k (sort keys %$cases) {
    my $c=$cases->{$k};
    my $s=delete $src->{$k};
    my $d=delete $g->{$k};
    my $ids=delete $rows{$k};
    die "input $k" unless $d && $ids && $s && $s->{wave} eq $c->{wave}
        && $d->{paths}==$s->{paths} && $d->{methods}==$s->{declarations} && $c->{gold}==keys %$ids;
    if (my $a=$older->{$k}) {
        die "parent $k" unless !$later->{$k} && $a->{digest} eq $d->{graph}
            && $a->{manifest} eq $s->{manifest} && $a->{input} eq $s->{roots}
            && $a->{parsed}==$s->{paths} && $a->{wave} eq $s->{wave};
    } else {
        die "missing graph $k" unless $later->{$k} && $later->{$k}{graph} eq $d->{graph}
            && $later->{$k}{wave} eq $s->{wave};
    }
    my ($deep,$bounded)=(0,0);
    for my $i (sort keys %$ids) {
        my $e=$ids->{$i};
        die "labels $k" unless $e->{repo} eq $c->{repo} && $e->{wave} eq $c->{wave};
        my ($orig,$valid,$bad);
        if ($older->{$k}) {
            my $p=$walk{$k}{$i}{1} || [-1,0];
            $orig=$p->[0];
            $bad=0+!!($p->[1]&4);
            $valid=$walk{$k}{$i}{3} ? $walk{$k}{$i}{3}[0] : -1;
        } else {
            my $r=delete $recent->{"$k/$i"} or die "missing $k $i";
            ($orig,$valid)=@$r{qw(original consistent)};
            my $p=$paths->{"$k/$i/original"};
            die "distance $k $i" if ($p?$p->{distance}:-1)!=$orig;
            $bad=0+!!($p && $p->{mismatches});
        }
        die "inconsistent $k $i" if $valid>0 && ($orig<1 || $valid<$orig)
            || !$bad && $orig!=$valid || !$orig || !$valid;
        $deep++ if $orig>0;
        $bounded++ if $orig>0 && $orig<=24;
        print join(',',@$c{qw(wave issue repo overlap)},$i,$e->{base},$orig,$valid,$bad),"\n";
    }
    die "distance $k" unless $deep==$c->{deep_receiver_targets} && $bounded==$c->{receiver_targets};
}
die "extras" if keys(%rows) || keys(%$g) || keys(%$src) || grep {$_->{wave} ne "eighteenth"} values %$recent;
