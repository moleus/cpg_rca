use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

for my $v(qw(twentieth twentyfirst)) {
    my $r=index_by("results/$v-contacts.csv",'issue');
    my $q=index_by("whole/results/$v/quality.csv",'issue');
    my $p=index_by("whole/results/$v/root-counts.csv",'issue');
    my $old=index_by("results/type-anchors.csv",'issue') if $v eq 'twentieth';
    my (%seen,%strict,%prod,%any,%without,%unique);
    for my $h(rows("results/$v-contact-paths.csv")) {
        my ($k,$s)=@$h{qw(issue source)};
        die $k unless $r->{$k} && $h->{path_sha256}=~/^[\da-f]{64}$/ &&
             $h->{multiplicity}>0 && $h->{production}=~/^[01]$/;
        if ($s=~/^frame_/) {
            die $k unless $h->{line}>0 && $h->{method_sha256}=~/^[\da-f]{64}$/ && $r->{$k}{path};
        } else {
            die $k if $h->{method_sha256} || $h->{line} || !$r->{$k}{$s};
        }
        next if $r->{$k}{logger} || $r->{$k}{stack};
        $seen{$k}=1;
        next unless $h->{multiplicity}==1;
        $unique{$k}=1;
        next unless $h->{production};
        $prod{$k}=1;
        $strict{$k}=1 if $s=~/path|frame/;
    }
    for my $k(keys %$r) {
        my $a=$r->{$k};
        is_deeply([@$a{qw(repo logs headers structured logger stack frames)}],
            [@{$q->{$k}}{qw(repo accepted exception_headers frame_records)},@{$p->{$k}}{qw(logger stack frames)}],"$k channels");
        is($a->{log_path},$old->{$k}{unique}+$old->{$k}{ambiguous},"$k path") if $v eq 'twentieth';
        next if $a->{logger} || $a->{stack};
        $without{$k}=1;
        $any{$k}=1 if grep {$_} @$a{qw(stem log_path log_unique log_file header_path header_unique header_file)};
    }
    is_deeply(\%seen,\%any,"$v contact");
    is_deeply(\%unique,\%any,"$v unique path available");
    my @totals;
    for my $bucket (\%without,\%any,\%prod,\%strict) {
        push @totals,scalar keys %$bucket,scalar grep {$r->{$_}{separate}} keys %$bucket;
    }
    is_deeply(\@totals,$v eq 'twentieth'?[17,13,7,6,7,6,3,2]:[62,15,27,11,23,9,16,6],"$v no roots");
    if (my $w=$ENV{ARCHIVE_INPUTS}) {
        for my $mode ('','detail') {
            my $suffix=$mode?'contact-paths':'contacts';
            open my $h,'-|',$^X,"$FindBin::Bin/root_contacts.pl",$w,$v,($mode?($mode):()) or die;
            open my $f,'<',"results/$v-$suffix.csv" or die;
            local $/;
            is(<$h>,<$f>,"$v $suffix");
            close $h or die;
        }
    }
}
done_testing;
