use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

sub hit { return $_[0] > 0 && $_[0] <= 10 ? 1 : 0 }

my %groups;
my $original=index_by('results/original-path-cases.csv','issue');
my %audit;
for my $file (@ARGV) {
    for my $r (rows($file)) {
        next unless $r->{primary};
        my ($w,$q)=@$r{qw(wave issue)};
        my $old=$w eq 'original';
        $audit{$w} //= $old ? $original : index_by("whole/results/$w/all-audit.csv",'issue');
        my $a=$audit{$w}{$q} or die $q;
        die "$q eligibility" unless ($old ? $a->{strict} : $a->{primary}) && $r->{gold}==$a->{gold};
        my %rec = (gold=>$r->{gold}, prior=>$old ? $a->{prior} : hit($a->{initialized}));
        for my $mode (qw(values receiver deep_receiver deep_bothcall)) {
            my $suffix=$old ? 'best' : 'targets';
            $rec{$mode} = $a->{$mode.'_'.$suffix}>0 ? 1 : 0;
        }
        if ($old) {
            $rec{distance} = $a->{deep_receiver_best}>0 && hit($a->{deep_receiver_through}) ? 1 : 0;
        } else {
            for my $mode (qw(distance stored supplied hard)) {
                $rec{$mode}=hit($a->{$mode});
            }
        }
        my @groups=('frozen');
        push @groups,'no_method' unless $r->{method} || $r->{fixed_method};
        push @groups,'no_file' unless $r->{stem} || $r->{fixed_stem};
        for my $g (@groups) {
            die "duplicate $q" if $groups{$w}{$g}{$q};
            $groups{$w}{$g}{$q}=\%rec;
        }
    }
}
my @columns=qw(gold prior values receiver deep_receiver deep_bothcall distance stored supplied hard);
print join(',',qw(wave cohort n need),@columns),"\n";
for my $w (qw(original ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth)) {
    next unless $groups{$w};
    for my $g (qw(frozen no_method no_file)) {
        my @members=values %{$groups{$w}{$g}};
        my %totals;
        for my $r (@members) {
            $totals{$_}+=$r->{$_} for keys %$r;
        }
        print join(',', $w, $g, scalar @members, int((4*@members+4)/5),
            map { $totals{$_} // '' } @columns), "\n";
    }
}
