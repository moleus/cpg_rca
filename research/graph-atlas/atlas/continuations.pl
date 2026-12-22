use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ReportFields qw(fields);
use ApacheFields qw(digest log_lines);
use Digest::SHA qw(sha256_hex);

my $root=shift or die 'expected mirrors';
my $old=index_by('results/distance-paired.csv','issue');
my %seen;
$ENV{GIT_NO_LAZY_FETCH}=$ENV{GIT_NO_REPLACE_OBJECTS}=1;
print "issue,wave,repo,lines,hash_lines,adjacent,resources,accepted_resources,files,interfaces,resolved,paths_sha256\n";
for my $w(qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth nineteenth twentieth)) {
    my @cases=rows("results/$w-pairs.csv");
    push @cases,rows('results/nineteenth-legacy-pairs.csv') if $w eq 'nineteenth';
    for my $p(@cases) {
        my ($k,$repo)=@$p{qw(issue repo)};
        unless ($w eq 'nineteenth' || $w eq 'twentieth') {
            next unless exists $old->{$k} && $old->{$k}{repo} eq $repo;
            delete $old->{$k};
        }
        die "$k repeated" if $seen{$k}++;
        my $f=fields("$root/$w",$k);
        die "$k fields" unless digest($f) eq $p->{fields_sha256};
        my @logs=log_lines($f->{description});
        die "$k logs" unless @logs==$p->{logs};
        my ($hash,$adjacent,$live)=(0,0,0);
        my (%resources,%inside);
        for my $line(split /\R|\x1c|\x1d|\x1e/,$f->{description}){
            my @entry=log_lines($line);
            if (@entry) { $live=1; next }
            if ($line=~/^\s*###\s+\S/){
                ++$hash;
                ++$adjacent if $live;
                if ($live && $line=~m{^\s*###\s+The error may exist in\s+((?:[\w\$-]+/)+[\w\$-]+\.xml)\s*$}){
                    ++$resources{$1};
                }
            } elsif ($line=~/^\s*(?:\x7b(?:no)?format\x7d|\x7bcode[^}]*\x7d)?\s*$/){
                $live=0;
            }
        }
        my (@pairs,$resolved);
        my ($xml,$java)=(0,0);
        for my $path(sort keys %resources){
            $inside{$path}=1 if grep {index($_,$path)>=0} @logs;
            (my $src=$path)=~s/\.xml$/.java/;
            open my $h,'-|','git','-C',"$root/$w/$repo.git",'ls-tree','-rz',$p->{parent} or die $!;
            local $/="\0";
            my ($x,$j)=(0,0);
            while (<$h>){
                next unless /^100(?:644|755) blob ([a-f0-9]{40})\t(.+)\0$/s;
                my ($oid,$name)=($1,$2);
                if ($name=~m{(?:^|/)\Q$path\E$}) {++$x}
                elsif ($name=~m{(?:^|/)\Q$src\E$}) {++$j}
                else {next}
                push @pairs,sha256_hex("$oid\t$name");
            }
            close $h or die $k;
            $xml+=$x; $java+=$j;
            ++$resolved if $x && $j==1;
        }
        print join(',',$k,$w,$repo,scalar @logs,$hash,$adjacent,scalar(keys %resources),scalar(keys %inside),
                   $xml,$java,$resolved//0,sha256_hex(join("\n",sort @pairs))),"\n";
    }
}
die 'missing records' unless !keys(%$old) && keys(%seen)==337;
